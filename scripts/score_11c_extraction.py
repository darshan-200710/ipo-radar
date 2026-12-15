#!/usr/bin/env python3
"""Score the 11C extractor against pre-frozen reviewed references.

Runs locally, calls only the extractor and pdftotext, and writes a private
scorecard. It never imports data or changes eligibility.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

SCALE = {'INR_lakh': Decimal('0.1'), 'INR_million': Decimal('1'), 'INR_crore': Decimal('10')}
REPO = Path(__file__).resolve().parents[1]
EXTRACTOR = REPO / 'scripts' / 'extract_filing_financials_11c.py'


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def expand(path: str) -> Path:
    return Path(os.path.expanduser(path))


def resolve_source(reference: dict, home: Path) -> Path:
    if reference.get('path'):
        return expand(reference['path'])
    name = reference['source_pdf']
    for candidate in (
        home / 'task09e' / 'filings' / name,
        home / 'task09e' / 'danish' / name,
        home / 'task09e' / 'scale' / name,
        home / 'task09c' / 'filings' / name,
    ):
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f'Cannot resolve reference source {name}')


def expected_million(value: str, unit: str) -> Decimal:
    return Decimal(value) * SCALE[unit]


def run_extractor(pdf: Path, output_dir: Path, basis: str, statement: str = 'pnl') -> tuple[int, dict]:
    command = [
        sys.executable,
        str(EXTRACTOR),
        str(pdf),
        '--output-dir',
        str(output_dir),
        '--basis',
        basis,
    ]
    if statement != 'pnl':
        command.extend(['--statement', statement])
    completed = subprocess.run(command, capture_output=True, text=True, timeout=300)
    stem = pdf.stem + ('.balance' if statement == 'balance' else '')
    result_path = output_dir / f'{stem}.json'
    abstention_path = output_dir / f'{stem}.abstention.json'
    if completed.returncode == 0 and result_path.exists():
        return 0, json.loads(result_path.read_text())
    if abstention_path.exists():
        return completed.returncode, json.loads(abstention_path.read_text())
    return completed.returncode, {
        'status': 'error',
        'reason': completed.stderr.strip() or completed.stdout.strip() or 'no output',
    }


def basis_for(reference: dict) -> str:
    basis = (reference.get('basis') or '').lower()
    if 'consolidated' in basis:
        return 'consolidated'
    if 'standalone' in basis:
        return 'standalone'
    return 'auto'


def score_reference(
    reference: dict, source: Path, output_dir: Path, run: dict
) -> dict:
    expected_records = {record['year_ended']: record for record in reference['records']}
    document = {
        'issuer': reference['issuer'],
        'source_pdf': reference['source_pdf'],
        'source_sha256': reference['sha256'],
        'expected_page': reference.get('pdf_page'),
        'expected_basis': reference.get('basis'),
        'expected_unit': reference.get('unit'),
        'requested_basis': basis_for(reference),
        'status': run.get('status'),
        'reason_code': run.get('reason_code'),
        'reason': run.get('reason'),
        'expected_records': len(expected_records),
        'extracted_records': 0,
        'revenue_exact': 0,
        'pat_exact': 0,
        'missing_years': [],
        'extra_years': [],
        'value_mismatches': [],
        'unit_match': False,
        'basis_match': False,
        'page_match': False,
        'duplicate_page_match': False,
    }
    if run.get('status') != 'extracted_for_review':
        document['missing_years'] = sorted(expected_records)
        return document

    extracted_records = {record['year_ended']: record for record in run['records']}
    document['extracted_records'] = len(extracted_records)
    document['pdf_page'] = run.get('pdf_page')
    document['unit'] = run.get('unit')
    document['basis'] = run.get('basis')
    document['unit_match'] = run.get('unit') == reference.get('unit')
    document['page_match'] = run.get('pdf_page') == reference.get('pdf_page')
    document['duplicate_page_match'] = reference.get('pdf_page') in run.get(
        'duplicate_statement_pages', []
    )
    expected_basis = (reference.get('basis') or '').lower()
    output_basis = (run.get('basis') or '').lower()
    if 'consolidated' in expected_basis:
        document['basis_match'] = 'consolidated' in output_basis
    elif 'standalone' in expected_basis:
        document['basis_match'] = (
            'standalone' in output_basis
            or run.get('basis_selection') == 'standalone_requested_unqualified_heading'
        )
    else:
        document['basis_match'] = output_basis == expected_basis
    document['missing_years'] = sorted(set(expected_records) - set(extracted_records))
    document['extra_years'] = sorted(set(extracted_records) - set(expected_records))
    unit = reference['unit']
    for year, expected in expected_records.items():
        actual = extracted_records.get(year)
        if not actual:
            continue
        revenue_ok = Decimal(actual['revenue_from_operations_million']) == expected_million(
            expected['revenue_from_operations'], unit
        )
        pat_ok = Decimal(actual['profit_after_tax_million']) == expected_million(
            expected['profit_after_tax'], unit
        )
        document['revenue_exact'] += int(revenue_ok)
        document['pat_exact'] += int(pat_ok)
        if not revenue_ok or not pat_ok:
            document['value_mismatches'].append(
                {
                    'year_ended': year,
                    'expected_revenue_million': str(expected_million(expected['revenue_from_operations'], unit)),
                    'extracted_revenue_million': actual['revenue_from_operations_million'],
                    'expected_pat_million': str(expected_million(expected['profit_after_tax'], unit)),
                    'extracted_pat_million': actual['profit_after_tax_million'],
                }
            )
    return document


def score_balance(reference: dict, output_dir: Path) -> dict:
    source = expand(reference['source_pdf'])
    code, run = run_extractor(source, output_dir, 'standalone', 'balance')
    expected_records = {record['year_ended']: record for record in reference['records']}
    result = {
        'issuer': reference['issuer'],
        'status': run.get('status'),
        'reason_code': run.get('reason_code'),
        'reason': run.get('reason'),
        'expected_records': len(expected_records),
        'extracted_records': 0,
        'assets_exact': 0,
        'net_worth_exact': 0,
        'borrowings_exact': 0,
        'borrowings_abstentions': [],
        'value_mismatches': [],
        'note': reference['status'],
    }
    if run.get('status') != 'extracted_for_review':
        return result
    actual_records = {record['year_ended']: record for record in run['records']}
    result['extracted_records'] = len(actual_records)
    result['borrowings_abstentions'] = run.get('borrowings_abstentions', [])
    for year, expected in expected_records.items():
        actual = actual_records.get(year)
        if not actual:
            result['value_mismatches'].append({'year_ended': year, 'reason': 'missing record'})
            continue
        assets_ok = Decimal(actual['total_assets']) == Decimal(expected['total_assets'])
        net_ok = Decimal(actual['net_worth']) == Decimal(expected['net_worth'])
        expected_borrowings = expected.get('borrowings')
        if expected_borrowings is None:
            borrow_ok = actual.get('borrowings') is None
        else:
            borrow_ok = actual.get('borrowings') is not None and Decimal(
                actual['borrowings']
            ) == Decimal(expected_borrowings)
        result['assets_exact'] += int(assets_ok)
        result['net_worth_exact'] += int(net_ok)
        result['borrowings_exact'] += int(borrow_ok)
        if not assets_ok or not net_ok or not borrow_ok:
            result['value_mismatches'].append(
                {
                    'year_ended': year,
                    'expected': expected,
                    'actual': {
                        'total_assets': actual['total_assets'],
                        'net_worth': actual['net_worth'],
                        'borrowings': actual.get('borrowings'),
                    },
                }
            )
    return result


def unseen_screen(documents: list[dict], output_dir: Path) -> dict:
    results = []
    for document in documents:
        source = Path(document['path'])
        source_hash_ok = source.exists() and sha256(source) == document['sha256']
        pnl_code, pnl = run_extractor(source, output_dir, 'auto', 'pnl')
        balance_code, balance = run_extractor(source, output_dir, 'auto', 'balance')
        results.append(
            {
                'ipo_id': document['ipo_id'],
                'issuer': document['issuer'],
                'sha256_verified': source_hash_ok,
                'pnl_status': pnl.get('status'),
                'pnl_reason_code': pnl.get('reason_code'),
                'pnl_pdf_page': pnl.get('pdf_page'),
                'pnl_records': len(pnl.get('records', [])),
                'pnl_basis': pnl.get('basis'),
                'pnl_unit': pnl.get('unit'),
                'balance_status': balance.get('status'),
                'balance_reason_code': balance.get('reason_code'),
                'balance_records': len(balance.get('records', [])),
                'values_admitted': 0,
            }
        )
    return {
        'purpose': 'post-freeze coverage and abstention screen; no reviewed values exist for these documents',
        'documents': results,
        'pnl_extracted': sum(1 for item in results if item['pnl_status'] == 'extracted_for_review'),
        'pnl_abstained': sum(1 for item in results if item['pnl_status'] != 'extracted_for_review'),
        'balance_extracted': sum(1 for item in results if item['balance_status'] == 'extracted_for_review'),
        'balance_abstained': sum(1 for item in results if item['balance_status'] != 'extracted_for_review'),
        'values_admitted': 0,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--references', required=True, type=Path)
    parser.add_argument('--reserved', type=Path)
    parser.add_argument('--balance-reference', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args(argv)
    os.umask(0o077)
    home = Path(os.path.expanduser('~/.config/ipo-radar/experiments'))
    output_dir = args.output.parent / 'extractions'
    output_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    references = json.loads(args.references.read_text())
    documents = []
    for reference in references['reviewed_09e'] + references['external_09d']:
        source = resolve_source(reference, home)
        actual_hash = sha256(source)
        if actual_hash != reference['sha256']:
            raise SystemExit(f'Reference hash mismatch for {reference["issuer"]}')
        code, run = run_extractor(source, output_dir, basis_for(reference), 'pnl')
        documents.append(score_reference(reference, source, output_dir, run))

    expected_total = sum(item['expected_records'] for item in documents)
    revenue_exact = sum(item['revenue_exact'] for item in documents)
    pat_exact = sum(item['pat_exact'] for item in documents)
    summary = {
        'documents_attempted': len(documents),
        'documents_extracted': sum(1 for item in documents if item['status'] == 'extracted_for_review'),
        'documents_abstained': sum(1 for item in documents if item['status'] != 'extracted_for_review'),
        'expected_annual_records': expected_total,
        'expected_values': expected_total * 2,
        'revenue_exact': revenue_exact,
        'pat_exact': pat_exact,
        'exact_values': revenue_exact + pat_exact,
        'exact_agreement_pct': round(
            100 * (revenue_exact + pat_exact) / (expected_total * 2), 4
        ) if expected_total else None,
        'unit_match_documents': sum(1 for item in documents if item['unit_match']),
        'basis_match_documents': sum(1 for item in documents if item['basis_match']),
        'page_match_documents': sum(1 for item in documents if item['page_match']),
        'duplicate_page_match_documents': sum(
            1 for item in documents if item['duplicate_page_match']
        ),
        'records_with_missing_years': sum(1 for item in documents if item['missing_years']),
        'records_with_value_mismatches': sum(1 for item in documents if item['value_mismatches']),
    }

    balance_result = None
    if args.balance_reference:
        balance_reference = json.loads(args.balance_reference.read_text())
        balance_result = score_balance(balance_reference, output_dir)
        balance_result['reference_sha256'] = sha256(args.balance_reference)

    reserved_result = None
    if args.reserved:
        reserved = json.loads(args.reserved.read_text())
        reserved_result = unseen_screen(reserved['documents'], output_dir)

    scorecard = {
        'schema_version': 1,
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'network_calls': 0,
        'extractor': {'path': str(EXTRACTOR), 'sha256': sha256(EXTRACTOR)},
        'references': {
            'path': str(args.references),
            'sha256': sha256(args.references),
            'created_at_utc': references.get('created_at_utc'),
        },
        'summary': summary,
        'documents': documents,
        'balance_development_example': balance_result,
        'unseen_screen': reserved_result,
        'model_eligibility': {
            'extraction_success_is_not_eligibility': True,
            'added_eligible_events': 0,
            'reason': 'no publication time verified, no exact event join, no database import; extraction artifacts remain review-only',
            'publication_time_inferred': False,
            'database_imported': False,
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    args.output.write_text(json.dumps(scorecard, indent=2) + '\n')
    os.chmod(args.output, 0o600)
    print(json.dumps({'summary': summary, 'balance': balance_result, 'unseen': {
        'pnl_extracted': reserved_result['pnl_extracted'] if reserved_result else None,
        'pnl_abstained': reserved_result['pnl_abstained'] if reserved_result else None,
        'balance_extracted': reserved_result['balance_extracted'] if reserved_result else None,
        'balance_abstained': reserved_result['balance_abstained'] if reserved_result else None,
    }}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
