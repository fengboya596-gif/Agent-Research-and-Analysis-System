from typing import Any, Callable
from uuid import uuid4

from module_1_spider.cninfo_query import SearchQuery, build_cninfo_payload, parse_announcement_list
from module_1_spider.entry import SpiderConfig, SpiderRequestError, download_pdf, run_spider_job
from module_2_parser.entry import ParserDataError, run_parser_job
from module_3_agent.entry import AgentWorkflowError, run_agent_workflow
from module_3_agent.financial_agent import LLMConfig, LLMConfigError
from module_4_logger.logger import build_event_fields, get_logger, log_event

logger = get_logger("api_pipeline")


# ──────────────────────────────────────────────
# Demo pipeline — 内置合成数据，无需网络
# ──────────────────────────────────────────────

_DEMO_TABLES: list[dict[str, Any]] = [
    {"company": "贵州茅台", "stock_code": "600519", "period": "2024-12-31", "metric": "营业总收入(万元)",  "value": 17388000.0, "report_type": "indicators", "source": "demo"},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2023-12-31", "metric": "营业总收入(万元)",  "value": 15032000.0, "report_type": "indicators", "source": "demo"},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2022-12-31", "metric": "营业总收入(万元)",  "value": 12754000.0, "report_type": "indicators", "source": "demo"},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2024-12-31", "metric": "净利润(万元)",       "value":  8623200.0, "report_type": "indicators", "source": "demo"},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2023-12-31", "metric": "净利润(万元)",       "value":  7472800.0, "report_type": "indicators", "source": "demo"},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2022-12-31", "metric": "净利润(万元)",       "value":  6274800.0, "report_type": "indicators", "source": "demo"},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2024-12-31", "metric": "净资产收益率(%)",    "value":      34.45, "report_type": "indicators", "source": "demo"},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2023-12-31", "metric": "净资产收益率(%)",    "value":      33.13, "report_type": "indicators", "source": "demo"},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2022-12-31", "metric": "净资产收益率(%)",    "value":      34.99, "report_type": "indicators", "source": "demo"},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2024-12-31", "metric": "每股收益(元)",       "value":      56.76, "report_type": "indicators", "source": "demo"},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2023-12-31", "metric": "每股收益(元)",       "value":      45.41, "report_type": "indicators", "source": "demo"},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2022-12-31", "metric": "每股收益(元)",       "value":      36.52, "report_type": "indicators", "source": "demo"},
]


def run_pipeline_demo(trace_id: str) -> dict[str, Any]:
    data_api_output: dict[str, Any] = {
        "source":        "demo",
        "stocks":        ["600519"],
        "total_records": len(_DEMO_TABLES),
        "status":        "ok",
        "errors":        [],
    }
    try:
        agent_output = run_agent_workflow({"tables": _DEMO_TABLES})
    except AgentWorkflowError as exc:
        agent_output = {
            "tasks": [], "input_tables": len(_DEMO_TABLES), "valid_records": 0,
            "issues": [{"error": str(exc)}], "comparisons": [], "status": "failed",
        }
    return {
        "trace_id": trace_id,
        "mode":     "demo",
        "data_api": data_api_output,
        "agent":    agent_output,
    }


# ──────────────────────────────────────────────
# Live pipeline (real CNINFO query)
# ──────────────────────────────────────────────

def run_pipeline_live(
    trace_id: str,
    spider_runner: Callable[..., dict[str, Any]] = run_spider_job,
) -> dict[str, Any]:
    fields = build_event_fields(
        trace_id=trace_id, stage="pipeline",
        cot="orchestrate spider -> parser -> agent", module_name="api",
    )
    log_event(logger, "info", "pipeline_started", **fields)

    try:
        spider_output = spider_runner(
            query_payload={"pageNum": 1, "pageSize": 30, "column": "szse", "tabName": "fulltext"}
        )
        parser_output = run_parser_job(spider_output, trace_id=trace_id)
        agent_output  = run_agent_workflow(parser_output)
    except (SpiderRequestError, ParserDataError, AgentWorkflowError) as exc:
        log_event(logger, "error", "pipeline_failed",
                  **build_event_fields(trace_id=trace_id, stage="pipeline",
                                       cot="pipeline execution failed", module_name="api",
                                       error=str(exc)))
        return {"trace_id": trace_id, "mode": "live", "status": "failed", "error": str(exc)}

    log_event(logger, "info", "pipeline_completed",
              **build_event_fields(trace_id=trace_id, stage="pipeline",
                                   cot="pipeline execution completed", module_name="api"))
    return {
        "trace_id": trace_id, "mode": "live", "status": "ok",
        "spider": spider_output, "parser": parser_output, "agent": agent_output,
    }


# ──────────────────────────────────────────────
# Search pipeline（巨潮真实公告查询）
# ──────────────────────────────────────────────

def run_pipeline_search(
    stocks: list[str],
    date_from: str,
    date_to: str,
    category: str,
    trace_id: str | None = None,
) -> dict[str, Any]:
    trace_id = trace_id or str(uuid4())
    cfg = SpiderConfig()

    log_event(logger, "info", "search_pipeline_started",
              **build_event_fields(trace_id=trace_id, stage="search",
                                   cot=f"query cninfo for stocks={stocks} date={date_from}~{date_to}",
                                   module_name="api"))

    import httpx

    # 1. 查询公告列表
    query = SearchQuery(stocks=stocks, date_from=date_from, date_to=date_to, category=category)
    payload = build_cninfo_payload(query)

    try:
        with httpx.Client(timeout=cfg.timeout_sec) as client:
            resp = client.post(f"{cfg.base_url}{cfg.endpoint}", data=payload,
                               headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.cninfo.com.cn/"})
            resp.raise_for_status()
            raw = resp.json()
    except Exception as exc:
        log_event(logger, "error", "search_query_failed",
                  **build_event_fields(trace_id=trace_id, stage="search",
                                       cot="cninfo query failed", module_name="api", error=str(exc)))
        return _empty_search_result(trace_id, error=f"巨潮查询失败: {exc}")

    announcements = parse_announcement_list(raw)
    if not announcements:
        return _empty_search_result(trace_id, error="未找到符合条件的公告，请调整搜索参数")

    log_event(logger, "info", "search_announcements_found",
              **build_event_fields(trace_id=trace_id, stage="search",
                                   cot=f"found {len(announcements)} announcements", module_name="api"))

    # 2. 下载前 N 份 PDF（最多 5 份，避免等待过久）
    pdf_bytes_map: dict[str, bytes] = {}
    pdf_company_map: dict[str, str] = {}   # pdf_url -> company name
    for ann in announcements[:5]:
        url     = ann["pdf_url"]
        company = ann.get("company", "")
        try:
            with httpx.Client(timeout=cfg.timeout_sec) as client:
                pdf_bytes_map[url]   = download_pdf(url, cfg, client=client)
                pdf_company_map[url] = company
        except Exception as exc:
            log_event(logger, "warning", "pdf_download_skipped",
                      **build_event_fields(trace_id=trace_id, stage="search",
                                           url=url, error=str(exc),
                                           cot="pdf download failed, skipping this file",
                                           module_name="api"))

    # 3. 构造 spider 输出
    spider_output = {
        "source": "cninfo-live",
        "raw_count": len(announcements),
        "pdf_urls": list(pdf_bytes_map.keys()),
        "absolute_pdf_urls": [ann["absolute_pdf_url"] for ann in announcements[:5]],
        "announcements": announcements,
        "status": "ok",
    }

    # 4. 解析（用 pdfplumber extractor + 归一化，传入公司名）
    from module_2_parser.entry import bytes_extractor_factory
    extractor = bytes_extractor_factory(
        pdf_bytes_map,
        trace_id=trace_id,
        company_map=pdf_company_map,
    )

    try:
        parser_output = run_parser_job(spider_output, extractor=extractor, trace_id=trace_id)
    except ParserDataError as exc:
        return _empty_search_result(trace_id, error=f"解析失败: {exc}",
                                    spider=spider_output)

    # 5. Agent 分析
    try:
        agent_output = run_agent_workflow(parser_output)
    except AgentWorkflowError as exc:
        agent_output = {
            "tasks": [], "input_tables": 0, "valid_records": 0,
            "issues": [{"error": str(exc)}], "comparisons": [],
            "status": "failed",
        }

    log_event(logger, "info", "search_pipeline_completed",
              **build_event_fields(trace_id=trace_id, stage="search",
                                   cot="search pipeline done", module_name="api"))
    return {
        "trace_id": trace_id,
        "mode": "search",
        "spider": spider_output,
        "parser": parser_output,
        "agent": agent_output,
    }


# ──────────────────────────────────────────────
# Data API pipeline（akshare 直连，替代爬虫方案）
# ──────────────────────────────────────────────

def run_pipeline_data_api(
    stocks: list[str],
    start_year: int = 2022,
    periods: int = 8,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """
    使用 akshare 直接获取结构化财务数据，跳过爬虫和 PDF 解析。

    每只股票独立调用 FinanceClient.fetch_all()，结果合并后
    传入 Agent 进行跨期对比分析。
    """
    from module_1_data_api.finance_client import DataQuery, FinanceClient, FinanceDataError

    trace_id = trace_id or str(uuid4())

    log_event(logger, "info", "data_api_pipeline_started",
              **build_event_fields(trace_id=trace_id, stage="data_api",
                                   cot=f"fetch akshare data for stocks={stocks}",
                                   module_name="api"))

    all_tables: list[dict[str, Any]] = []
    fetch_errors: list[dict[str, Any]] = []
    client = FinanceClient()

    for stock_code in stocks:
        query = DataQuery(stock_code=stock_code, start_year=start_year, periods=periods)
        try:
            result = client.fetch_all(query)
            all_tables.extend(result.get("tables", []))
            if result.get("errors"):
                fetch_errors.append({"stock_code": stock_code, "errors": result["errors"]})
        except FinanceDataError as exc:
            fetch_errors.append({"stock_code": stock_code, "error": str(exc)})
            log_event(logger, "warning", "data_api_stock_failed",
                      **build_event_fields(trace_id=trace_id, stage="data_api",
                                           cot="stock data fetch failed, continuing",
                                           module_name="api", error=str(exc)))

    if not all_tables:
        return {
            "trace_id": trace_id,
            "mode":     "data_api",
            "error":    "所有股票数据获取失败，请检查股票代码或网络连接",
            "data_api": {"source": "akshare", "stocks": stocks, "total_records": 0,
                         "status": "failed", "errors": fetch_errors},
            "agent":    {"tasks": [], "input_tables": 0, "valid_records": 0,
                         "issues": [], "comparisons": [], "status": "failed"},
        }

    data_api_output: dict[str, Any] = {
        "source":        "akshare",
        "stocks":        stocks,
        "total_records": len(all_tables),
        "status":        "ok" if not fetch_errors else "partial",
        "errors":        fetch_errors,
    }

    # 尝试加载 LLM 配置（未设置环境变量时静默跳过）
    try:
        llm_config = LLMConfig.from_env()
        log_event(logger, "info", "data_api_llm_enabled",
                  **build_event_fields(trace_id=trace_id, stage="data_api",
                                       cot=f"LLM enabled: model={llm_config.model}",
                                       module_name="api"))
    except LLMConfigError:
        llm_config = None
        log_event(logger, "info", "data_api_llm_skipped",
                  **build_event_fields(trace_id=trace_id, stage="data_api",
                                       cot="LLM_API_KEY not set, skipping LLM report",
                                       module_name="api"))

    try:
        agent_output = run_agent_workflow({"tables": all_tables}, llm_config=llm_config)
    except AgentWorkflowError as exc:
        agent_output = {
            "tasks": [], "input_tables": len(all_tables), "valid_records": 0,
            "issues": [{"error": str(exc)}], "comparisons": [], "report": None,
            "status": "failed",
        }

    log_event(logger, "info", "data_api_pipeline_completed",
              **build_event_fields(trace_id=trace_id, stage="data_api",
                                   cot="data api pipeline done", module_name="api"))
    return {
        "trace_id": trace_id,
        "mode":     "data_api",
        "data_api": data_api_output,
        "agent":    agent_output,
    }


def _empty_search_result(trace_id: str, error: str, spider: dict | None = None) -> dict[str, Any]:
    return {
        "trace_id": trace_id,
        "mode": "search",
        "error": error,
        "spider": spider or {"source": "cninfo-live", "raw_count": 0, "pdf_urls": [],
                             "absolute_pdf_urls": [], "status": "failed"},
        "parser": {"input_pdf_count": 0, "tables": [], "missing_values": [], "status": "failed"},
        "agent":  {"tasks": [], "input_tables": 0, "valid_records": 0,
                   "issues": [], "comparisons": [], "status": "failed"},
    }
