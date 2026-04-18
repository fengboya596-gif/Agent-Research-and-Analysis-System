"""
金融报表字段归一化模块。

pdfplumber 提取的是原始表格（列名是"项目"/"2024年度"等），
本模块将其转换为 Agent 需要的标准格式：
    { company, period, metric, value, page, pdf_url }
"""

import re
from typing import Any

# 识别"期间"列的正则（年报/半年报/季报标题）
_PERIOD_PATTERN = re.compile(
    r"(20\d{2})"                        # 年份
    r"(?:年?(?:度|[一二三四]季度|上半年|下半年)?)?"
    r"(?:[年\-/]\d{1,2}(?:[月\-/]\d{1,2}(?:日)?)?)?",
    re.UNICODE,
)

# 识别"指标名称"列的关键词（通常是第一列）
_METRIC_COL_HINTS = {"项目", "科目", "指标", "名称", "项", "科", "内容", "摘要"}

# 无意义行过滤
_SKIP_ROW_HINTS = {
    "", "合计", "小计", "总计", "注：", "备注", "单位", "说明",
    "（续）", "（接上页）",
}

_INTERNAL_KEYS = {"page", "total_pages", "pdf_url", "is_financial_table"}


def _detect_period(text: str) -> str | None:
    """从列名中提取期间字符串，如 '2024年度' -> '2024'。"""
    m = _PERIOD_PATTERN.search(str(text))
    if m and m.group(1):
        return m.group(0).strip()
    return None


def _find_metric_col(columns: list[str]) -> str | None:
    """找指标名称列（优先匹配关键词，其次取第一列）。"""
    for col in columns:
        if col.strip() in _METRIC_COL_HINTS:
            return col
    return columns[0] if columns else None


def normalize_rows(
    raw_rows: list[dict[str, Any]],
    company: str,
    pdf_url: str,
) -> list[dict[str, Any]]:
    """
    将 pdfplumber 提取的原始行列表归一化为标准结构。

    转换规则：
    - 找到"指标名称"列 → 作为 metric
    - 找到所有含年份的列 → 每列对应一条 { period, value } 记录
    - 如果没有找到期间列 → 保留原始行，period=None，value=None
    - 过滤掉无实质内容的行
    """
    if not raw_rows:
        return []

    # 获取数据列（去掉内部字段）
    sample = raw_rows[0]
    columns = [k for k in sample.keys() if k not in _INTERNAL_KEYS]
    if not columns:
        return []

    metric_col = _find_metric_col(columns)
    period_cols: dict[str, str] = {}   # col_name -> period_str
    for col in columns:
        if col == metric_col:
            continue
        p = _detect_period(col)
        if p:
            period_cols[col] = p

    normalized: list[dict[str, Any]] = []

    for row in raw_rows:
        page = row.get("page")
        raw_metric = row.get(metric_col, "") if metric_col else ""
        metric = str(raw_metric).strip() if raw_metric is not None else ""

        # 过滤无效行
        if not metric or metric in _SKIP_ROW_HINTS or len(metric) > 60:
            continue

        if period_cols:
            # 每个期间列生成一条标准记录
            for col, period in period_cols.items():
                raw_val = row.get(col)
                normalized.append({
                    "company": company,
                    "period":  period,
                    "metric":  metric,
                    "value":   raw_val,          # None 由 parser 的 NULL 策略处理
                    "page":    page,
                    "pdf_url": pdf_url,
                })
        else:
            # 没有识别到期间列，保留原始行供人工审查
            normalized.append({
                "company": company,
                "period":  None,
                "metric":  metric,
                "value":   None,
                "page":    page,
                "pdf_url": pdf_url,
            })

    return normalized
