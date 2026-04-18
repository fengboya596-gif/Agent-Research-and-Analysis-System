"""
Real PDF table extractor using pdfplumber.

Strict NULL policy: every unresolvable cell is set to None.
Every failure is logged with the page number for full traceability.
After raw extraction, rows are normalized via normalizer.normalize_rows().
"""

import io
from typing import Any

from module_4_logger.logger import build_event_fields, get_logger, log_event

logger = get_logger("module_2_parser.pdf_extractor")

_KNOWN_FINANCIAL_KEYWORDS = {
    "营业收入", "营业利润", "净利润", "资产总计", "负债合计",
    "revenue", "profit", "income", "assets", "liabilities",
    "归属", "每股", "现金流", "资本", "权益",
}


def _safe_numeric(raw: Any) -> float | None:
    """Convert raw cell value to float; return None instead of guessing."""
    if raw is None or str(raw).strip() in ("", "-", "—", "N/A", "n/a", "－"):
        return None
    cleaned = str(raw).replace(",", "").replace(" ", "").replace("，", "")
    try:
        return float(cleaned)
    except ValueError:
        return None


def _looks_financial(header_row: list[Any]) -> bool:
    joined = " ".join(str(h) for h in header_row if h).lower()
    return any(kw.lower() in joined for kw in _KNOWN_FINANCIAL_KEYWORDS)


def extract_from_pdf_bytes(
    pdf_bytes: bytes,
    pdf_url: str,
    company: str = "",
    trace_id: str = "unset",
) -> list[dict[str, Any]]:
    """
    Extract and normalize structured rows from PDF bytes.

    Returns standard {company, period, metric, value, page, pdf_url} rows.
    Page-level errors are logged and skipped; never raises.
    """
    try:
        import pdfplumber  # noqa: PLC0415
    except ImportError:
        log_event(
            logger, "error", "pdfplumber_not_installed",
            **build_event_fields(
                stage="parser", cot="pdfplumber is required for real PDF parsing",
                trace_id=trace_id, module_name="module_2_parser.pdf_extractor",
                error="pip install pdfplumber",
            ),
        )
        return []

    from module_2_parser.normalizer import normalize_rows  # noqa: PLC0415

    raw_rows: list[dict[str, Any]] = []

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            total_pages = len(pdf.pages)
            for page_num, page in enumerate(pdf.pages, start=1):
                try:
                    tables = page.extract_tables() or []
                    for table in tables:
                        if not table or len(table) < 2:
                            continue

                        header_row = [str(h).strip() if h else "" for h in table[0]]
                        is_financial = _looks_financial(header_row)

                        for row in table[1:]:
                            if not row or all(c is None for c in row):
                                continue

                            row_dict: dict[str, Any] = {
                                "page":               page_num,
                                "total_pages":        total_pages,
                                "pdf_url":            pdf_url,
                                "is_financial_table": is_financial,
                            }
                            for col_idx, header in enumerate(header_row):
                                key = header or f"col_{col_idx}"
                                raw = row[col_idx] if col_idx < len(row) else None
                                row_dict[key] = (
                                    _safe_numeric(raw) if is_financial
                                    else (str(raw).strip() if raw is not None else None)
                                )
                            raw_rows.append(row_dict)

                except Exception as page_exc:  # noqa: BLE001
                    log_event(
                        logger, "error", "parser_page_failed",
                        **build_event_fields(
                            stage="parser",
                            cot="page-level extraction failed; row skipped",
                            trace_id=trace_id,
                            module_name="module_2_parser.pdf_extractor",
                            page=page_num,
                            url=pdf_url,
                            error=str(page_exc),
                        ),
                    )
    except Exception as exc:  # noqa: BLE001
        log_event(
            logger, "error", "parser_pdf_open_failed",
            **build_event_fields(
                stage="parser", cot="could not open pdf bytes",
                trace_id=trace_id,
                module_name="module_2_parser.pdf_extractor",
                url=pdf_url, error=str(exc),
            ),
        )
        return []

    log_event(
        logger, "info", "parser_pdf_raw_extracted",
        **build_event_fields(
            stage="parser",
            cot=f"raw rows extracted before normalization: {len(raw_rows)}",
            trace_id=trace_id,
            module_name="module_2_parser.pdf_extractor",
            url=pdf_url,
        ),
    )

    normalized = normalize_rows(raw_rows, company=company, pdf_url=pdf_url)

    log_event(
        logger, "info", "parser_pdf_normalized",
        **build_event_fields(
            stage="parser",
            cot=f"normalized rows ready for agent: {len(normalized)}",
            trace_id=trace_id,
            module_name="module_2_parser.pdf_extractor",
            url=pdf_url,
        ),
    )

    return normalized
