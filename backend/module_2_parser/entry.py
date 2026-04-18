from dataclasses import dataclass
from typing import Any, Protocol

from module_4_logger.logger import build_event_fields, get_logger, log_event

logger = get_logger("module_2_parser")


@dataclass
class ParserConfig:
    required_fields: tuple[str, ...] = ("company", "period", "metric", "value")


class ParserDataError(RuntimeError):
    pass


class Extractor(Protocol):
    def __call__(self, pdf_url: str) -> list[dict[str, Any]]:
        """Return parsed rows; missing values must be None, never guessed."""


def default_extractor(_pdf_url: str) -> list[dict[str, Any]]:
    return []


def bytes_extractor_factory(
    pdf_bytes_map: dict[str, bytes],
    trace_id: str = "unset",
    company_map: dict[str, str] | None = None,
) -> Extractor:
    """
    Build an extractor that pulls real PDF bytes from a pre-fetched map
    and runs pdfplumber + field normalization on them.
    company_map: pdf_url -> company name, used by normalizer.
    """
    from module_2_parser.pdf_extractor import extract_from_pdf_bytes

    def _extractor(pdf_url: str) -> list[dict[str, Any]]:
        pdf_bytes = pdf_bytes_map.get(pdf_url)
        if pdf_bytes is None:
            raise ParserDataError(f"No bytes available for url: {pdf_url}")
        company = (company_map or {}).get(pdf_url, "")
        return extract_from_pdf_bytes(
            pdf_bytes, pdf_url, company=company, trace_id=trace_id
        )

    return _extractor


def _normalize_row(
    row: dict[str, Any],
    required_fields: tuple[str, ...],
) -> tuple[dict[str, Any], list[str]]:
    normalized = dict(row)
    missing: list[str] = []
    for field in required_fields:
        if field not in normalized or normalized[field] in ("", [], {}):
            normalized[field] = None
            missing.append(field)
    return normalized, missing


def run_parser_job(
    spider_payload: dict[str, Any],
    extractor: Extractor | None = None,
    config: ParserConfig | None = None,
    trace_id: str = "unset",
) -> dict[str, Any]:
    parser_cfg = config or ParserConfig()
    parse_func = extractor or default_extractor
    pdf_urls = spider_payload.get("pdf_urls", [])

    log_event(
        logger, "info", "parser_job_started",
        **build_event_fields(
            stage="parser",
            cot="extract financial tables from downloaded PDFs",
            trace_id=trace_id,
            module_name="module_2_parser",
        ),
    )

    records: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []

    for pdf_url in pdf_urls:
        try:
            rows = parse_func(pdf_url)
        except Exception as exc:  # noqa: BLE001
            issues.append({"pdf_url": pdf_url, "page": None, "error": str(exc)})
            log_event(
                logger, "error", "parser_pdf_failed",
                **build_event_fields(
                    stage="parser",
                    cot="failed before page-level parsing",
                    trace_id=trace_id,
                    module_name="module_2_parser",
                    url=pdf_url,
                    page=None,
                    error=str(exc),
                ),
            )
            continue

        for row in rows:
            page = row.get("page")
            if page is None:
                error = "missing page number in parsed row"
                issues.append({"pdf_url": pdf_url, "page": None, "error": error})
                log_event(
                    logger, "error", "parser_row_invalid",
                    **build_event_fields(
                        stage="parser",
                        cot="row rejected due to missing page metadata",
                        trace_id=trace_id,
                        module_name="module_2_parser",
                        url=pdf_url,
                        page=None,
                        error=error,
                    ),
                )
                continue

            normalized, missing_fields = _normalize_row(row, parser_cfg.required_fields)
            normalized["pdf_url"] = pdf_url
            records.append(normalized)

            if missing_fields:
                issues.append({
                    "pdf_url": pdf_url,
                    "page": page,
                    "error": "missing fields replaced by NULL",
                    "missing_fields": missing_fields,
                })
                log_event(
                    logger, "warning", "parser_missing_fields",
                    **build_event_fields(
                        stage="parser",
                        cot="strict null policy applied, no hallucinated values",
                        trace_id=trace_id,
                        module_name="module_2_parser",
                        url=pdf_url,
                        page=page,
                        error=f"missing fields: {missing_fields}",
                    ),
                )

    status = "ok" if not issues else "partial_with_issues"
    if pdf_urls and not records:
        raise ParserDataError("No parseable records extracted from provided PDFs.")

    return {
        "input_pdf_count": len(pdf_urls),
        "tables": records,
        "missing_values": issues,
        "status": status,
    }


if __name__ == "__main__":
    print(run_parser_job({"pdf_urls": []}))
