#!/usr/bin/env python3
"""Conservative 11C filing extractor for restated profit-and-loss tables.

Reads one local PDF, discovers a restated statement page, and extracts annual
revenue from operations and profit after tax for review. It never imports a
database, infers publication time, or converts a missing value to zero.

The extractor deliberately abstains on ambiguous headings, bases, units,
periods, row labels, column alignment, duplicate statements with conflicting
values, and split/multi-page tables.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

SCHEMA_VERSION = 1

STATEMENT_HEADING = re.compile(
    r'^\s*(?:Annexure\s*[-–—:]?\s*[IVXLC\d.]+\s*[-–—:]?\s*)?'
    r'(?:(?:Restated|Consolidated|Standalone)\s+){0,3}'
    r'Statement\s+of\s+(?:(?:Consolidated|Standalone)\s+)?Profit\s+(?:and|&)\s+Loss\b',
    re.I,
)
BALANCE_HEADING = re.compile(
    r'^\s*Summary\s+(?:of\s+)?(?:Restated\s+)?(?:Consolidated\s+|Standalone\s+)?'
    r'Balance\s+Sheet(?:\s+Data)?\b',
    re.I,
)
REVENUE_ROW = re.compile(
    r'^\s*(?:[A-Z]{1,6}\s+|\d{1,3}\s+)?Revenue\s+from\s+operations\b', re.I
)
PAT_ROW = re.compile(
    r'^\s*(?:[A-Z]{1,6}\s+|\d{1,3}\s+)?(?:Restated\s+)?Profit\s*'
    r'(?:/\s*\(Loss\)\s*)?for\s+(?:the\s+)?(?:year|period)'
    r'(?:\s*/\s*(?:year|period))?\b(?!\s+attributable)(?!\s+from\s+continuing)',
    re.I,
)
TAX_EVIDENCE = re.compile(r'tax\s+expenses?\b', re.I)
NUMBER = re.compile(r'(?<![\w.])\(?-?\d[\d,]*\.\d{2}\)?(?![\w.])')
UNIT = re.compile(
    r'(?:\bINR\b|₹|\bRs\.?\b)[^\n]{0,40}?\b(lakhs?|lacs?|millions?|crores?)\b',
    re.I,
)
DATE_NUMERIC = re.compile(r'\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b')
DATE_DMY = re.compile(r'\b(\d{1,2})\s+([A-Za-z]{3,9})[,\s]+(\d{4})\b')
DATE_MDY = re.compile(r'\b([A-Za-z]{3,9})\s+(\d{1,2}),?\s+(\d{4})\b')
YEAR = re.compile(r'\b((?:19|20)\d{2})\b')

MONTHS = {
    name.lower(): number
    for number, name in enumerate(
        [
            'January', 'February', 'March', 'April', 'May', 'June',
            'July', 'August', 'September', 'October', 'November', 'December',
        ],
        1,
    )
}
MONTHS.update({name[:3]: number for name, number in list(MONTHS.items())})

UNIT_SCALE = {
    'INR_lakh': Decimal('0.1'),
    'INR_million': Decimal('1'),
    'INR_crore': Decimal('10'),
}


class ExtractionError(ValueError):
    """A deliberate abstention with a stable reason code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _date_or_none(day: str, month: str | int | None, year: str) -> date | None:
    try:
        return date(int(year), int(month), int(day))
    except (TypeError, ValueError):
        return None


def _dates_in_text(text: str) -> list[tuple[int, date, str]]:
    found: list[tuple[int, date, str]] = []
    for match in DATE_NUMERIC.finditer(text):
        parsed = _date_or_none(match.group(1), match.group(2), match.group(3))
        if parsed:
            found.append((match.start(), parsed, match.group(0)))
    for match in DATE_DMY.finditer(text):
        month = MONTHS.get(match.group(2).lower())
        parsed = _date_or_none(match.group(1), month, match.group(3))
        if parsed:
            found.append((match.start(), parsed, match.group(0)))
    for match in DATE_MDY.finditer(text):
        month = MONTHS.get(match.group(1).lower())
        parsed = _date_or_none(match.group(2), month, match.group(3))
        if parsed:
            found.append((match.start(), parsed, match.group(0)))
    return found


def dates_in_header(text: str) -> list[tuple[int, date, str]]:
    """Return dates in a reconstructed column header.

    Reconstructed headers can contain layout contamination, and a date may be
    split across source lines (``March 31`` / ``2023``). Prefer normal patterns,
    then fall back to a month name with a nearby day and year in the same
    column band.
    """
    found = _dates_in_text(text)
    if found:
        return found
    fallback: list[tuple[int, date, str]] = []
    for match in re.finditer(r'\b([A-Za-z]{3,9})\b', text):
        month = MONTHS.get(match.group(1).lower())
        if not month:
            continue
        before = re.findall(r'\b(\d{1,2})\b', text[:match.start()][-40:])
        after = re.findall(r'\b(\d{1,2})\b', text[match.end():][:40])
        years = YEAR.findall(text[match.end():][:60])
        day = None
        for candidate in ((after[0] if after else None), (before[-1] if before else None)):
            if candidate and 1 <= int(candidate) <= 31:
                day = candidate
                break
        if day and years:
            parsed = _date_or_none(day, month, years[0])
            if parsed:
                fallback.append((match.start(), parsed, f'{match.group(1)} {day} {years[0]}'))
    return fallback


def parse_amount(raw: str) -> Decimal:
    text = raw.strip()
    parenthesized = text.startswith('(') and text.endswith(')')
    if parenthesized:
        text = text[1:-1]
    text = text.replace(',', '')
    if not re.fullmatch(r'-?\d+\.\d{2}', text):
        raise ExtractionError('invalid_amount', f'Unsupported amount: {raw!r}')
    value = Decimal(text)
    return -value if parenthesized else value


def amounts_in_row(row: str) -> list[tuple[int, int, str, Decimal]]:
    result = []
    for match in NUMBER.finditer(row):
        result.append((match.start(), match.end(), match.group(0), parse_amount(match.group(0))))
    return result


def canonical_unit(text: str) -> tuple[str, str]:
    matches = UNIT.findall(text)
    if not matches:
        raise ExtractionError('unit_missing', 'No explicit INR/Rs/rupee lakh, million or crore unit line')
    canonical = set()
    for token in matches:
        token = token.lower()
        if token.startswith(('lakh', 'lac')):
            canonical.add('INR_lakh')
        elif token.startswith('million'):
            canonical.add('INR_million')
        elif token.startswith('crore'):
            canonical.add('INR_crore')
    if len(canonical) != 1:
        raise ExtractionError('unit_ambiguous', f'Conflicting or unrecognized units: {sorted(canonical)}')
    unit = canonical.pop()
    evidence = next(
        line.strip() for line in text.splitlines() if UNIT.search(line)
    )
    return unit, evidence


def _unique_row(lines: list[str], pattern: re.Pattern[str], label: str) -> tuple[int, str]:
    found = [(index, line) for index, line in enumerate(lines) if pattern.match(line)]
    if len(found) != 1:
        raise ExtractionError(
            f'{label}_row_count', f'Expected exactly one {label} row; found {len(found)}'
        )
    return found[0]


def _column_header(
    lines: list[str], heading_index: int, revenue_index: int, lower: float, upper: float
) -> dict:
    parts: list[str] = []
    line_parts: list[str] = []
    for line in lines[heading_index + 1:revenue_index]:
        tokens = [(m.start(), m.end(), m.group()) for m in re.finditer(r'\S+', line)]
        selected = [token for start, end, token in tokens if lower <= (start + end) / 2 < upper]
        if selected:
            joined = ' '.join(selected)
            parts.append(joined)
            line_parts.append(joined)
    return {'text': ' '.join(parts), 'lines': line_parts}


def _global_date_assignments(
    lines: list[str], heading_index: int, revenue_index: int, centers: list[float]
) -> dict[int, list[tuple[date, str]]]:
    """Assign same-line header dates to the nearest amount column.

    Tightly spaced columns can place the day token of one header just across the
    midpoint used for token reconstruction. Assigning complete date spans, not
    individual tokens, avoids dropping a day and is used only as a fallback or
    corroboration for a column whose own text has no full date.
    """
    assignments: dict[int, list[tuple[date, str]]] = {}
    for line in lines[heading_index + 1:revenue_index]:
        for start, parsed, raw in _dates_in_text(line):
            center = start + len(raw) / 2
            distances = sorted((abs(center - column_center), index) for index, column_center in enumerate(centers))
            if len(distances) > 1 and abs(distances[0][0] - distances[1][0]) < 1:
                continue
            assignments.setdefault(distances[0][1], []).append((parsed, raw))
    return assignments


def extract_pnl_page(page: str, pdf_page: int) -> dict:
    lines = page.splitlines()
    heading_indexes = [i for i, line in enumerate(lines) if STATEMENT_HEADING.match(line)]
    if len(heading_indexes) != 1:
        raise ExtractionError(
            'statement_heading_count',
            f'Expected exactly one restated statement heading; found {len(heading_indexes)}',
        )
    heading_index = heading_indexes[0]
    revenue_index, revenue_row = _unique_row(lines, REVENUE_ROW, 'revenue')
    if revenue_index <= heading_index:
        raise ExtractionError('revenue_before_heading', 'Revenue row precedes the statement heading')
    pat_index, pat_row = _unique_row(lines[heading_index:], PAT_ROW, 'profit_after_tax')
    pat_index += heading_index
    if pat_index <= revenue_index:
        raise ExtractionError('pat_before_revenue', 'PAT row precedes the revenue row')
    if not any(TAX_EVIDENCE.search(line) for line in lines[revenue_index:pat_index]):
        raise ExtractionError('tax_evidence_missing', 'No tax-expense row between revenue and PAT')

    header_region = '\n'.join(lines[heading_index:revenue_index + 1])
    unit, unit_evidence = canonical_unit(header_region)
    heading = lines[heading_index].strip()
    if re.search(r'\bconsolidated\b', heading, re.I):
        basis = 'restated consolidated'
        basis_evidence = 'consolidated qualifier on statement heading'
    elif re.search(r'\bstandalone\b', heading, re.I):
        basis = 'restated standalone'
        basis_evidence = 'standalone qualifier on statement heading'
    else:
        basis = 'restated_unqualified'
        basis_evidence = 'no consolidated or standalone qualifier on statement heading'

    revenue_values = amounts_in_row(revenue_row)
    pat_values = amounts_in_row(pat_row)
    if len(revenue_values) < 2:
        raise ExtractionError('insufficient_columns', 'Fewer than two amount columns')
    if len(revenue_values) != len(pat_values):
        raise ExtractionError(
            'amount_column_mismatch',
            f'Revenue has {len(revenue_values)} amounts; PAT has {len(pat_values)}',
        )

    centers = [(start + end) / 2 for start, end, _, _ in revenue_values]
    boundaries = [0.0]
    boundaries.extend((centers[i] + centers[i + 1]) / 2 for i in range(len(centers) - 1))
    boundaries.append(float(max([len(revenue_row), len(pat_row)] + [len(line) for line in lines[heading_index:revenue_index + 1]]) + 1))

    for start, end, _, _ in pat_values:
        center = (start + end) / 2
        if not any(boundaries[i] <= center < boundaries[i + 1] for i in range(len(centers))):
            raise ExtractionError('amount_alignment', 'PAT amount is not aligned to a revenue column')

    records = []
    excluded = []
    headers = []
    seen_years = set()
    global_dates = _global_date_assignments(lines, heading_index, revenue_index, centers)
    for index, (start, end, raw_revenue, revenue_decimal) in enumerate(revenue_values):
        header = _column_header(
            lines, heading_index, revenue_index, boundaries[index], boundaries[index + 1]
        )
        found_dates = [item for item in dates_in_header(header['text']) if item[1]]
        if not found_dates:
            found_dates = [
                (0, parsed, raw) for parsed, raw in global_dates.get(index, [])
            ]
        if not found_dates:
            raise ExtractionError(
                'period_date_missing', f'No period date for column {index + 1}: {header["text"]!r}'
            )
        period_end = max(item[1] for item in found_dates)
        header_record = {
            'column_index': index,
            'header': header['text'],
            'period_end': period_end.isoformat(),
            'date_evidence': sorted({item[2] for item in found_dates}),
        }
        headers.append(header_record)
        if (period_end.month, period_end.day) != (3, 31):
            excluded.append(
                {
                    'column_index': index,
                    'period_end': period_end.isoformat(),
                    'header': header['text'],
                    'reason': 'period end is not March 31',
                }
            )
            continue
        fiscal_year = period_end.year
        if fiscal_year in seen_years:
            raise ExtractionError('duplicate_fiscal_year', f'Duplicate annual period {fiscal_year}')
        seen_years.add(fiscal_year)
        revenue = revenue_decimal
        pat = pat_values[index][3]
        records.append(
            {
                'fiscal_year': fiscal_year,
                'year_ended': period_end.isoformat(),
                'unit': unit,
                'revenue_from_operations': str(revenue),
                'profit_after_tax': str(pat),
                'revenue_from_operations_million': str(revenue * UNIT_SCALE[unit]),
                'profit_after_tax_million': str(pat * UNIT_SCALE[unit]),
                'column_index': index,
            }
        )
    if not records:
        raise ExtractionError('no_annual_periods', 'No annual March 31 columns found')
    records.sort(key=lambda record: record['fiscal_year'], reverse=True)

    return {
        'status': 'extracted_for_review',
        'pdf_page': pdf_page,
        'basis': basis,
        'basis_evidence': basis_evidence,
        'unit': unit,
        'unit_evidence': unit_evidence,
        'scale_to_million': str(UNIT_SCALE[unit]),
        'records': records,
        'excluded_interim_columns': excluded,
        'columns': headers,
        'evidence': {
            'heading': heading,
            'revenue_row': revenue_row,
            'profit_after_tax_row': pat_row,
            'tax_evidence_rows': [line.strip() for line in lines[revenue_index:pat_index] if TAX_EVIDENCE.search(line)],
        },
        'publication_time_inferred': False,
        'database_imported': False,
        'restatement': True,
        'restatement_flag': True,
        'currency': 'INR',
        'publication_evidence': {
            'status': 'not_established',
            'note': 'retrospective restated statement; no pre-cutoff publication time verified',
        },
    }


def _unique_balance_row(lines: list[str], pattern: re.Pattern[str], label: str) -> tuple[int, str]:
    return _unique_row(lines, pattern, label)


def _amount_columns(row: str) -> list[tuple[int, int, str, Decimal]]:
    return amounts_in_row(row)


def _amounts_mapped_to_columns(
    row: str, centers: list[float]
) -> dict[int, tuple[Decimal, str]]:
    mapped: dict[int, tuple[Decimal, str]] = {}
    for start, end, raw, value in amounts_in_row(row):
        center = (start + end) / 2
        index = min(range(len(centers)), key=lambda i: abs(center - centers[i]))
        if index in mapped:
            raise ExtractionError('amount_alignment', f'Multiple amounts map to one column: {row!r}')
        mapped[index] = (value, raw)
    return mapped


def extract_balance_sheet_page(page: str, pdf_page: int) -> dict:
    """Extract a summary balance sheet with total assets, net worth and borrowings.

    Borrowings are admitted only where both long-term and short-term rows are
    numeric, or where a single total-borrowings row exists. A printed dash is
    treated as unavailable, never as zero.
    """
    lines = page.splitlines()
    heading_indexes = [i for i, line in enumerate(lines) if BALANCE_HEADING.match(line)]
    if len(heading_indexes) != 1:
        raise ExtractionError(
            'balance_heading_count',
            f'Expected exactly one summary balance-sheet heading; found {len(heading_indexes)}',
        )
    heading_index = heading_indexes[0]
    assets_index, assets_row = _unique_balance_row(
        lines, re.compile(r'^\s*TOTAL\s+ASSETS\b', re.I), 'total_assets'
    )
    if assets_index <= heading_index:
        raise ExtractionError('assets_before_heading', 'Total assets row precedes the heading')
    amount_line_indexes = [
        index for index in range(heading_index + 1, assets_index) if NUMBER.search(lines[index])
    ]
    if not amount_line_indexes:
        raise ExtractionError('balance_table_missing', 'No amount row found before total assets')
    first_data_index = amount_line_indexes[0]
    try:
        net_index, net_row = _unique_balance_row(
            lines, re.compile(r'^\s*(?:Total\s+shareholders[’\']?\s+funds|Net\s+worth)\b', re.I),
            'net_worth',
        )
    except ExtractionError as exc:
        raise ExtractionError('net_worth_row_count', str(exc)) from exc

    unit, unit_evidence = canonical_unit('\n'.join(lines[heading_index:assets_index + 1]))
    heading = lines[heading_index].strip()
    if re.search(r'\bconsolidated\b', heading, re.I):
        basis = 'restated consolidated'
        basis_evidence = 'consolidated qualifier on balance-sheet heading'
    elif re.search(r'\bstandalone\b', heading, re.I):
        basis = 'restated standalone'
        basis_evidence = 'standalone qualifier on balance-sheet heading'
    else:
        basis = 'restated_unqualified'
        basis_evidence = 'no consolidated or standalone qualifier on balance-sheet heading'

    assets_values = _amount_columns(assets_row)
    if len(assets_values) < 2:
        raise ExtractionError('insufficient_columns', 'Fewer than two total-assets columns')
    centers = [(start + end) / 2 for start, end, _, _ in assets_values]
    boundaries = [0.0]
    boundaries.extend((centers[i] + centers[i + 1]) / 2 for i in range(len(centers) - 1))
    boundaries.append(float(max([len(assets_row), len(net_row)] + [len(line) for line in lines[heading_index:first_data_index + 1]]) + 1))

    total_borrowings = None
    long_borrowings = None
    short_borrowings = None
    try:
        _, total_borrowings = _unique_balance_row(
            lines, re.compile(r'^\s*Total\s+borrowings\b', re.I), 'total_borrowings'
        )
    except ExtractionError:
        try:
            _, long_borrowings = _unique_balance_row(
                lines, re.compile(r'^\s*Long[- ]term\s+borrowings\b', re.I), 'long_term_borrowings'
            )
            _, short_borrowings = _unique_balance_row(
                lines, re.compile(r'^\s*Short[- ]term\s+borrowings\b', re.I), 'short_term_borrowings'
            )
        except ExtractionError:
            long_borrowings = short_borrowings = None
    total_borrowings_by_column = (
        _amounts_mapped_to_columns(total_borrowings, centers) if total_borrowings else {}
    )
    long_by_column = _amounts_mapped_to_columns(long_borrowings, centers) if long_borrowings else {}
    short_by_column = _amounts_mapped_to_columns(short_borrowings, centers) if short_borrowings else {}

    net_by_column = _amounts_mapped_to_columns(net_row, centers)
    if len(net_by_column) != len(centers):
        raise ExtractionError('net_worth_amount_count', 'Net worth is missing in one or more columns')

    records = []
    excluded = []
    headers = []
    borrowings_abstentions = []
    seen_years = set()
    global_dates = _global_date_assignments(lines, heading_index, first_data_index, centers)
    for index, (start, end, raw_assets, assets_value) in enumerate(assets_values):
        header = _column_header(
            lines, heading_index, first_data_index, boundaries[index], boundaries[index + 1]
        )
        found_dates = [item for item in dates_in_header(header['text']) if item[1]]
        if not found_dates:
            found_dates = [(0, parsed, raw) for parsed, raw in global_dates.get(index, [])]
        if not found_dates:
            raise ExtractionError(
                'period_date_missing', f'No period date for balance-sheet column {index + 1}'
            )
        period_end = max(item[1] for item in found_dates)
        headers.append(
            {
                'column_index': index,
                'header': header['text'],
                'period_end': period_end.isoformat(),
                'date_evidence': sorted({item[2] for item in found_dates}),
            }
        )
        if (period_end.month, period_end.day) != (3, 31):
            excluded.append(
                {
                    'column_index': index,
                    'period_end': period_end.isoformat(),
                    'header': header['text'],
                    'reason': 'period end is not March 31',
                }
            )
            continue
        fiscal_year = period_end.year
        if fiscal_year in seen_years:
            raise ExtractionError('duplicate_fiscal_year', f'Duplicate annual period {fiscal_year}')
        seen_years.add(fiscal_year)
        net_value = net_by_column[index][0]
        borrowings_value = None
        if total_borrowings_by_column:
            if index in total_borrowings_by_column:
                borrowings_value = total_borrowings_by_column[index][0]
            else:
                borrowings_abstentions.append(
                    {'fiscal_year': fiscal_year, 'reason': 'total borrowings not numeric or absent'}
                )
        elif long_by_column or short_by_column:
            if index in long_by_column and index in short_by_column:
                borrowings_value = long_by_column[index][0] + short_by_column[index][0]
            else:
                borrowings_abstentions.append(
                    {
                        'fiscal_year': fiscal_year,
                        'reason': 'long- and short-term borrowings are not both numeric',
                    }
                )
        else:
            borrowings_abstentions.append(
                {'fiscal_year': fiscal_year, 'reason': 'no total or component borrowings rows'}
            )
        record = {
            'fiscal_year': fiscal_year,
            'year_ended': period_end.isoformat(),
            'unit': unit,
            'total_assets': str(assets_value),
            'net_worth': str(net_value),
            'borrowings': str(borrowings_value) if borrowings_value is not None else None,
            'total_assets_million': str(assets_value * UNIT_SCALE[unit]),
            'net_worth_million': str(net_value * UNIT_SCALE[unit]),
            'borrowings_million': (
                str(borrowings_value * UNIT_SCALE[unit]) if borrowings_value is not None else None
            ),
            'column_index': index,
        }
        records.append(record)
    if not records:
        raise ExtractionError('no_annual_periods', 'No annual March 31 balance-sheet columns found')
    records.sort(key=lambda record: record['fiscal_year'], reverse=True)

    return {
        'status': 'extracted_for_review',
        'statement': 'summary_balance_sheet',
        'pdf_page': pdf_page,
        'basis': basis,
        'basis_evidence': basis_evidence,
        'unit': unit,
        'unit_evidence': unit_evidence,
        'scale_to_million': str(UNIT_SCALE[unit]),
        'records': records,
        'excluded_interim_columns': excluded,
        'columns': headers,
        'net_worth_proxy': 'total_shareholders_funds',
        'borrowings_abstentions': borrowings_abstentions,
        'evidence': {
            'heading': heading,
            'total_assets_row': assets_row,
            'net_worth_row': net_row,
            'total_borrowings_row': total_borrowings,
            'long_term_borrowings_row': long_borrowings,
            'short_term_borrowings_row': short_borrowings,
        },
        'restatement': True,
        'restatement_flag': True,
        'currency': 'INR',
        'publication_evidence': {
            'status': 'not_established',
            'note': 'retrospective restated summary balance sheet; no pre-cutoff publication time verified',
        },
        'publication_time_inferred': False,
        'database_imported': False,
    }


def _select_duplicate_result(results: list[dict]) -> dict:
    results.sort(key=lambda result: (len(result['records']), -result['pdf_page']), reverse=True)
    chosen = results[0]
    if len(results) > 1:
        signatures = {json.dumps(result['records'], sort_keys=True) for result in results}
        if len(signatures) != 1:
            raise ExtractionError(
                'conflicting_duplicate_statements',
                'Duplicate statement pages contain different annual values',
            )
    return chosen


def _candidate_pages(pages: list[str]) -> list[dict]:
    candidates = []
    for page_number, page in enumerate(pages, 1):
        lines = page.splitlines()
        headings = [line.strip() for line in lines if STATEMENT_HEADING.match(line)]
        if not headings:
            continue
        revenue_rows = [line for line in lines if REVENUE_ROW.match(line)]
        if len(revenue_rows) != 1:
            continue
        heading = headings[0]
        if re.search(r'\bconsolidated\b', heading, re.I):
            basis = 'consolidated'
        elif re.search(r'\bstandalone\b', heading, re.I):
            basis = 'standalone'
        else:
            basis = 'unqualified'
        candidates.append(
            {'page': page_number, 'heading': heading, 'basis': basis, 'revenue_row': revenue_rows[0]}
        )
    return candidates


def extract_pdf(pdf: Path, basis: str = 'auto') -> dict:
    data = pdf.read_bytes()
    if not data.startswith(b'%PDF-') or b'%%EOF' not in data[-2048:]:
        raise ExtractionError('invalid_pdf', 'Invalid PDF envelope')
    try:
        run = subprocess.run(
            ['pdftotext', '-layout', str(pdf), '-'],
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ExtractionError('pdftotext_failed', f'pdftotext failed: {exc}') from exc
    try:
        pages = run.stdout.decode('utf-8', errors='strict').split('\f')
    except UnicodeDecodeError as exc:
        raise ExtractionError('text_decode_failed', 'Extracted text is not valid UTF-8') from exc
    candidates = _candidate_pages(pages)
    if not candidates:
        raise ExtractionError('no_statement_candidate', 'No restated statement page with a revenue row')
    selected = candidates
    basis_selection = 'auto'
    if basis != 'auto':
        selected = [candidate for candidate in candidates if candidate['basis'] == basis]
        if not selected and basis == 'standalone':
            # A statement without an explicit qualifier can only be selected as
            # standalone by the operator when no explicit standalone page exists.
            selected = [candidate for candidate in candidates if candidate['basis'] == 'unqualified']
            if selected:
                basis_selection = 'standalone_requested_unqualified_heading'
        if not selected:
            raise ExtractionError(
                'no_statement_for_basis',
                f'No {basis} statement candidate; found {sorted({c["basis"] for c in candidates})}',
            )
    elif len({candidate['basis'] for candidate in candidates}) > 1:
        raise ExtractionError(
            'multiple_bases',
            'Multiple statement bases found; pass --basis standalone or --basis consolidated',
        )

    results = []
    failures = []
    for candidate in selected:
        try:
            results.append(extract_pnl_page(pages[candidate['page'] - 1], candidate['page']))
        except ExtractionError as exc:
            failures.append({'page': candidate['page'], 'code': exc.code, 'message': str(exc)})
    if not results:
        if failures:
            first = failures[0]
            raise ExtractionError(first['code'], first['message'])
        raise ExtractionError('extraction_failed', 'No candidate could be extracted')

    results.sort(key=lambda result: (len(result['records']), -result['pdf_page']), reverse=True)
    chosen = _select_duplicate_result(results)
    chosen['duplicate_statement_pages'] = sorted({result['pdf_page'] for result in results})
    chosen['candidate_pages'] = candidates
    chosen['failed_candidate_pages'] = failures
    chosen['basis_requested'] = basis
    chosen['basis_selection'] = basis_selection
    chosen['schema_version'] = SCHEMA_VERSION
    chosen['source_pdf'] = pdf.name
    chosen['sha256'] = hashlib.sha256(data).hexdigest()
    chosen['extracted_at_utc'] = datetime.now(timezone.utc).isoformat()
    chosen['method'] = 'pdftotext -layout; strict heading, basis, unit, row, period and alignment checks'
    chosen['pdf_pages'] = len([page for page in pages if page.strip()])
    return chosen


def extract_balance_pdf(pdf: Path, basis: str = 'auto') -> dict:
    data = pdf.read_bytes()
    if not data.startswith(b'%PDF-') or b'%%EOF' not in data[-2048:]:
        raise ExtractionError('invalid_pdf', 'Invalid PDF envelope')
    try:
        run = subprocess.run(
            ['pdftotext', '-layout', str(pdf), '-'],
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ExtractionError('pdftotext_failed', f'pdftotext failed: {exc}') from exc
    try:
        pages = run.stdout.decode('utf-8', errors='strict').split('\f')
    except UnicodeDecodeError as exc:
        raise ExtractionError('text_decode_failed', 'Extracted text is not valid UTF-8') from exc

    candidates = []
    for page_number, page in enumerate(pages, 1):
        lines = page.splitlines()
        headings = [line.strip() for line in lines if BALANCE_HEADING.match(line)]
        if not headings or not any(re.match(r'^\s*TOTAL\s+ASSETS\b', line, re.I) for line in lines):
            continue
        heading = headings[0]
        if re.search(r'\bconsolidated\b', heading, re.I):
            candidate_basis = 'consolidated'
        elif re.search(r'\bstandalone\b', heading, re.I):
            candidate_basis = 'standalone'
        else:
            candidate_basis = 'unqualified'
        candidates.append({'page': page_number, 'heading': heading, 'basis': candidate_basis})
    if not candidates:
        raise ExtractionError('no_balance_candidate', 'No summary balance-sheet page with total assets')

    selected = candidates
    basis_selection = 'auto'
    if basis != 'auto':
        selected = [candidate for candidate in candidates if candidate['basis'] == basis]
        if not selected and basis == 'standalone':
            selected = [candidate for candidate in candidates if candidate['basis'] == 'unqualified']
            if selected:
                basis_selection = 'standalone_requested_unqualified_heading'
        if not selected:
            raise ExtractionError(
                'no_balance_for_basis',
                f'No {basis} balance-sheet candidate; found {sorted({c["basis"] for c in candidates})}',
            )
    elif len({candidate['basis'] for candidate in candidates}) > 1:
        raise ExtractionError(
            'multiple_bases',
            'Multiple balance-sheet bases found; pass --basis standalone or --basis consolidated',
        )

    results = []
    failures = []
    for candidate in selected:
        try:
            results.append(
                extract_balance_sheet_page(pages[candidate['page'] - 1], candidate['page'])
            )
        except ExtractionError as exc:
            failures.append({'page': candidate['page'], 'code': exc.code, 'message': str(exc)})
    if not results:
        if failures:
            first = failures[0]
            raise ExtractionError(first['code'], first['message'])
        raise ExtractionError('extraction_failed', 'No balance-sheet candidate could be extracted')
    chosen = _select_duplicate_result(results)
    chosen['duplicate_statement_pages'] = sorted({result['pdf_page'] for result in results})
    chosen['candidate_pages'] = candidates
    chosen['failed_candidate_pages'] = failures
    chosen['basis_requested'] = basis
    chosen['basis_selection'] = basis_selection
    chosen['schema_version'] = SCHEMA_VERSION
    chosen['source_pdf'] = pdf.name
    chosen['sha256'] = hashlib.sha256(data).hexdigest()
    chosen['extracted_at_utc'] = datetime.now(timezone.utc).isoformat()
    chosen['method'] = 'pdftotext -layout; strict summary balance-sheet heading, unit, rows and period checks'
    chosen['pdf_pages'] = len([page for page in pages if page.strip()])
    return chosen


def _atomic_write(path: Path, text: str) -> None:
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(text)
    os.replace(temporary, path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf', type=Path)
    parser.add_argument('--output-dir', required=True, type=Path)
    parser.add_argument(
        '--basis',
        choices=['auto', 'standalone', 'consolidated', 'unqualified'],
        default='auto',
        help='Statement basis to select; auto abstains when multiple bases exist',
    )
    parser.add_argument(
        '--statement',
        choices=['pnl', 'balance'],
        default='pnl',
        help='Extract the restated profit-and-loss statement or a summary balance sheet',
    )
    parser.add_argument('--expected-sha256', help='Reject unless the source PDF hash matches')
    args = parser.parse_args(argv)
    os.umask(0o077)
    args.output_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    base_name = args.pdf.stem + ('.balance' if args.statement == 'balance' else '')
    try:
        sha = hashlib.sha256(args.pdf.read_bytes()).hexdigest()
        if args.expected_sha256 and sha != args.expected_sha256.lower():
            raise ExtractionError('source_hash_mismatch', 'PDF SHA-256 does not match the expected value')
        result = (
            extract_balance_pdf(args.pdf, args.basis)
            if args.statement == 'balance'
            else extract_pdf(args.pdf, args.basis)
        )
        _atomic_write(args.output_dir / f'{base_name}.json', json.dumps(result, indent=2) + '\n')
        page = subprocess.run(
            ['pdftotext', '-layout', '-f', str(result['pdf_page']), '-l', str(result['pdf_page']),
             str(args.pdf), '-'],
            capture_output=True,
            check=True,
        ).stdout
        _atomic_write(args.output_dir / f'{base_name}.evidence.txt', page.decode('utf-8', errors='strict'))
        print(
            json.dumps(
                {
                    'file': args.pdf.name,
                    'pdf_page': result['pdf_page'],
                    'basis': result['basis'],
                    'unit': result['unit'],
                    'annual_records': len(result['records']),
                    'status': result['status'],
                }
            )
        )
        return 0
    except (ExtractionError, OSError, subprocess.CalledProcessError) as exc:
        code = exc.code if isinstance(exc, ExtractionError) else 'io_or_pdftotext_error'
        record = {
            'status': 'abstained',
            'source_pdf': args.pdf.name,
            'reason_code': code,
            'reason': str(exc),
            'abstained_at_utc': datetime.now(timezone.utc).isoformat(),
            'publication_time_inferred': False,
            'database_imported': False,
        }
        _atomic_write(args.output_dir / f'{base_name}.abstention.json', json.dumps(record, indent=2) + '\n')
        print(json.dumps(record), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
