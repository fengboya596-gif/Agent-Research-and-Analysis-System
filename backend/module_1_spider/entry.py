from dataclasses import dataclass
from typing import Any

import httpx

from module_4_logger.logger import get_logger, log_event

logger = get_logger("module_1_spider")


@dataclass
class SpiderConfig:
    base_url: str = "https://www.cninfo.com.cn"
    endpoint: str = "/new/hisAnnouncement/query"
    download_prefix: str = "http://static.cninfo.com.cn/"
    max_retries: int = 3
    timeout_sec: float = 15.0


class SpiderRequestError(RuntimeError):
    pass


def _fetch_once(client: httpx.Client, config: SpiderConfig, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    response = client.post(f"{config.base_url}{config.endpoint}", data=payload or {})
    response.raise_for_status()
    return response.json()


def _request_with_retry(
    client: httpx.Client,
    config: SpiderConfig,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    last_error: Exception | None = None
    for retry in range(1, config.max_retries + 1):
        try:
            log_event(
                logger,
                "info",
                "spider_request_attempt",
                module_name="module_1_spider",
                cot="request cninfo announcement endpoint",
                request_retry={"attempt": retry, "max": config.max_retries},
                url=f"{config.base_url}{config.endpoint}",
            )
            return _fetch_once(client, config, payload=payload)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            log_event(
                logger,
                "warning",
                "spider_request_retry",
                module_name="module_1_spider",
                error=str(exc),
                request_retry={"attempt": retry, "max": config.max_retries},
                cot="retry failed network request",
            )

    raise SpiderRequestError(f"CNINFO spider failed after retries: {last_error}")


def fetch_announcements(
    config: SpiderConfig,
    client: httpx.Client | None = None,
    query_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    local_client = client or httpx.Client(timeout=config.timeout_sec)
    should_close = client is None

    try:
        payload = _request_with_retry(local_client, config, payload=query_payload)
        announcements = payload.get("announcements") or []
        urls = [item.get("adjunctUrl") for item in announcements if item.get("adjunctUrl")]
        return {
            "source": "cninfo",
            "raw_count": len(announcements),
            "pdf_urls": urls,
            "status": "ok",
        }
    finally:
        if should_close:
            local_client.close()


def download_pdf(
    relative_url: str,
    config: SpiderConfig,
    client: httpx.Client | None = None,
) -> bytes:
    local_client = client or httpx.Client(timeout=config.timeout_sec)
    should_close = client is None
    full_url = f"{config.download_prefix}{relative_url.lstrip('/')}"

    try:
        last_error: Exception | None = None
        for retry in range(1, config.max_retries + 1):
            try:
                log_event(
                    logger,
                    "info",
                    "spider_pdf_download_attempt",
                    module_name="module_1_spider",
                    cot="download pdf from cninfo static host",
                    request_retry={"attempt": retry, "max": config.max_retries},
                    url=full_url,
                )
                response = local_client.get(full_url)
                response.raise_for_status()
                return response.content
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                log_event(
                    logger,
                    "warning",
                    "spider_pdf_download_retry",
                    module_name="module_1_spider",
                    error=str(exc),
                    request_retry={"attempt": retry, "max": config.max_retries},
                    url=full_url,
                    cot="retry failed pdf download",
                )
        raise SpiderRequestError(f"PDF download failed after retries: {last_error}")
    finally:
        if should_close:
            local_client.close()


def run_spider_job(
    config: SpiderConfig | None = None,
    client: httpx.Client | None = None,
    query_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = config or SpiderConfig()
    result = fetch_announcements(cfg, client=client, query_payload=query_payload)
    result["absolute_pdf_urls"] = [
        f"{cfg.download_prefix}{path.lstrip('/')}" for path in result["pdf_urls"]
    ]
    return result


if __name__ == "__main__":
    default_payload = {
        "pageNum": 1,
        "pageSize": 30,
        "column": "szse",
        "tabName": "fulltext",
    }
    print(run_spider_job(query_payload=default_payload))
