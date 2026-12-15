"""Task 11C — synthetic fixtures for conservative restated-statement extraction."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests" / "fixtures" / "11c"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "extract_filing_financials_11c",
        REPO / "scripts" / "extract_filing_financials_11c.py",
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def extractor():
    return _load_module()


def _page(name: str) -> str:
    return (FIXTURES / name).read_text()


def test_standalone_lakh_indian_grouping_and_parentheses(extractor):
    result = extractor.extract_pnl_page(_page("pnl_standalone_lakh.txt"), 7)
    assert result["status"] == "extracted_for_review"
    assert result["basis"] == "restated_unqualified"
    assert result["unit"] == "INR_lakh"
    assert result["scale_to_million"] == "0.1"
    assert result["publication_time_inferred"] is False
    assert result["database_imported"] is False
    assert [(record["fiscal_year"], record["revenue_from_operations"], record["profit_after_tax"]) for record in result["records"]] == [
        (2024, "123456.78", "-2345.67"),
        (2023, "98765.40", "3210.98"),
    ]
    assert result["records"][0]["revenue_from_operations_million"] == "12345.678"
    assert result["records"][0]["profit_after_tax_million"] == "-234.567"


def test_consolidated_million_shifted_headers_and_interim_exclusion(extractor):
    result = extractor.extract_pnl_page(_page("pnl_consolidated_million_shifted.txt"), 9)
    assert result["basis"] == "restated consolidated"
    assert result["unit"] == "INR_million"
    assert [record["fiscal_year"] for record in result["records"]] == [2025, 2024]
    assert [record["column_index"] for record in result["records"]] == [1, 2]
    assert len(result["excluded_interim_columns"]) == 1
    assert result["excluded_interim_columns"][0]["period_end"] == "2025-12-31"
    assert result["records"][0]["revenue_from_operations"] == "23456.78"
    assert result["records"][1]["profit_after_tax"] == "3456.78"


def test_crore_conversion(extractor):
    result = extractor.extract_pnl_page(_page("pnl_crore.txt"), 2)
    assert result["unit"] == "INR_crore"
    assert result["scale_to_million"] == "10"
    assert result["records"][0]["revenue_from_operations_million"] == "12345.60"
    assert result["records"][0]["profit_after_tax_million"] == "2345.60"


def test_multi_page_or_split_table_abstains(extractor):
    with pytest.raises(extractor.ExtractionError) as error:
        extractor.extract_pnl_page(_page("pnl_multi_page.txt"), 1)
    assert error.value.code == "profit_after_tax_row_count"


def test_dash_cell_is_not_zero(extractor):
    with pytest.raises(extractor.ExtractionError) as error:
        extractor.extract_pnl_page(_page("pnl_dash.txt"), 1)
    assert error.value.code == "amount_column_mismatch"


def test_conflicting_units_abstain(extractor):
    with pytest.raises(extractor.ExtractionError) as error:
        extractor.extract_pnl_page(_page("pnl_conflicting_unit.txt"), 1)
    assert error.value.code == "unit_ambiguous"


def test_missing_period_abstains(extractor):
    with pytest.raises(extractor.ExtractionError) as error:
        extractor.extract_pnl_page(_page("pnl_missing_period.txt"), 1)
    assert error.value.code == "period_date_missing"


def test_summary_balance_sheet_fields_and_borrowings_abstention(extractor):
    result = extractor.extract_balance_sheet_page(_page("balance_summary_lakh.txt"), 1)
    assert result["statement"] == "summary_balance_sheet"
    assert result["net_worth_proxy"] == "total_shareholders_funds"
    assert [(record["fiscal_year"], record["total_assets"], record["net_worth"], record["borrowings"]) for record in result["records"]] == [
        (2025, "3000.00", "1500.00", "300.00"),
        (2024, "2000.00", "1000.00", None),
    ]
    assert result["borrowings_abstentions"] == [
        {"fiscal_year": 2024, "reason": "long- and short-term borrowings are not both numeric"}
    ]


def test_conflicting_duplicate_statements_abstain(extractor):
    base = {
        "pdf_page": 4,
        "records": [{"fiscal_year": 2025, "revenue_from_operations": "100.00"}],
    }
    same = {
        "pdf_page": 8,
        "records": [{"fiscal_year": 2025, "revenue_from_operations": "100.00"}],
    }
    assert extractor._select_duplicate_result([base, same])["pdf_page"] == 4

    conflict = {
        "pdf_page": 8,
        "records": [{"fiscal_year": 2025, "revenue_from_operations": "101.00"}],
    }
    with pytest.raises(extractor.ExtractionError) as error:
        extractor._select_duplicate_result([base, conflict])
    assert error.value.code == "conflicting_duplicate_statements"


def test_empty_scanned_page_abstains(extractor):
    with pytest.raises(extractor.ExtractionError) as error:
        extractor.extract_pnl_page("", 1)
    assert error.value.code == "statement_heading_count"
