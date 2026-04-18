from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from module_4_logger.logger import get_logger, log_event

logger = get_logger("module_3_agent")


@dataclass
class AgentConfig:
    key_field_company: str = "company"
    key_field_metric: str = "metric"
    value_field: str = "value"
    period_field: str = "period"
    strict_null_check: bool = True


class AgentWorkflowError(RuntimeError):
    pass


def _dispatch_tasks() -> list[str]:
    return ["validation", "comparison", "reporting"]


def _validate_records(records: list[dict[str, Any]], config: AgentConfig) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    valid: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []

    for idx, row in enumerate(records):
        required = [config.key_field_company, config.key_field_metric, config.period_field]
        missing_key = [field for field in required if not row.get(field)]
        if missing_key:
            issues.append(
                {
                    "stage": "validation",
                    "row_index": idx,
                    "error": f"missing key fields: {missing_key}",
                    "row": row,
                }
            )
            continue
        if config.strict_null_check and row.get(config.value_field) is None:
            issues.append(
                {
                    "stage": "validation",
                    "row_index": idx,
                    "error": "value is NULL, skipped from comparison",
                    "row": row,
                }
            )
            continue
        valid.append(row)

    return valid, issues


def _compare_records(records: list[dict[str, Any]], config: AgentConfig) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in records:
        key = (str(row[config.key_field_company]), str(row[config.key_field_metric]))
        grouped.setdefault(key, []).append(row)

    comparisons: list[dict[str, Any]] = []
    for (company, metric), rows in grouped.items():
        rows_sorted = sorted(rows, key=lambda x: str(x.get(config.period_field)))
        if len(rows_sorted) < 2:
            comparisons.append(
                {
                    "company": company,
                    "metric": metric,
                    "baseline_period": rows_sorted[0][config.period_field],
                    "target_period": None,
                    "baseline_value": rows_sorted[0][config.value_field],
                    "target_value": None,
                    "delta": None,
                    "change_ratio": None,
                }
            )
            continue

        baseline = rows_sorted[-2]
        target = rows_sorted[-1]
        baseline_value = baseline[config.value_field]
        target_value = target[config.value_field]
        delta = target_value - baseline_value
        change_ratio = None if baseline_value == 0 else delta / baseline_value
        comparisons.append(
            {
                "company": company,
                "metric": metric,
                "baseline_period": baseline[config.period_field],
                "target_period": target[config.period_field],
                "baseline_value": baseline_value,
                "target_value": target_value,
                "delta": delta,
                "change_ratio": change_ratio,
            }
        )
    return comparisons


def run_agent_workflow(
    parser_payload: dict[str, Any],
    config: AgentConfig | None = None,
    llm_config: Any | None = None,
) -> dict[str, Any]:
    """
    主工作流：验证 → 对比 → （可选）LLM 诊断报告。

    Parameters
    ----------
    parser_payload : 包含 "tables" 字段的字典，通常来自 FinanceClient.fetch_all()
    config         : AgentConfig，控制字段映射和 NULL 策略
    llm_config     : LLMConfig（来自 financial_agent 模块）；传入时启用 LLM 报告，
                     None 时跳过 LLM 步骤（不影响 comparisons 输出）

    Returns
    -------
    {
        "tasks":         ["validation", "comparison", "reporting"],
        "input_tables":  int,
        "valid_records": int,
        "issues":        [...],
        "comparisons":   [...],
        "status":        "ok" | "partial_with_issues",
        "report":        {...} | None,   # 仅 llm_config 不为 None 时有值
    }
    """
    cfg = config or AgentConfig()
    tasks = _dispatch_tasks()
    records: list[dict[str, Any]] = parser_payload.get("tables", [])

    log_event(
        logger,
        "info",
        "agent_workflow_started",
        module_name="module_3_agent",
        cot=(
            "dispatch deterministic subtasks: validation -> comparison -> reporting"
            f"{'(+LLM)' if llm_config is not None else ''}"
        ),
    )

    valid_records, validation_issues = _validate_records(records, cfg)
    comparisons = _compare_records(valid_records, cfg)

    for issue in validation_issues:
        log_event(
            logger,
            "warning",
            "agent_validation_issue",
            module_name="module_3_agent",
            error=issue["error"],
            cot="record excluded to avoid hallucinated analysis",
        )

    status = "ok" if not validation_issues else "partial_with_issues"
    if records and not valid_records:
        raise AgentWorkflowError("No valid records available for comparison after validation.")

    # ── 可选：LLM 财务诊断报告 ────────────────────────────────────────────────
    report: dict[str, Any] | None = None
    if llm_config is not None and comparisons:
        from module_3_agent.financial_agent import FinancialAgent  # lazy import

        # 从 comparisons 提取公司信息（多公司时取第一个）
        company    = comparisons[0].get("company", "")
        stock_code = _infer_stock_code(records)

        report = FinancialAgent(llm_config).generate_report(
            comparisons=comparisons,
            company=company,
            stock_code=stock_code,
        )
        log_event(
            logger,
            "info",
            "agent_llm_report_appended",
            module_name="module_3_agent",
            cot=f"LLM report status={report.get('status')}, rating={report.get('rating')}",
        )

    return {
        "tasks":         tasks,
        "input_tables":  len(records),
        "valid_records": len(valid_records),
        "issues":        validation_issues,
        "comparisons":   comparisons,
        "status":        status,
        "report":        report,
    }


def _infer_stock_code(records: list[dict[str, Any]]) -> str:
    """从 records 中提取第一个非空的 stock_code。"""
    for row in records:
        code = row.get("stock_code", "")
        if code:
            return str(code)
    return ""


if __name__ == "__main__":
    print(run_agent_workflow({"tables": []}))
