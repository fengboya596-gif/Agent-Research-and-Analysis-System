"""
A 股上市公司财务数据获取客户端。

依赖安装：
    pip install akshare pandas

基本用法：
    from module_1_data_api.finance_client import FinanceClient, DataQuery

    client = FinanceClient()
    result = client.fetch_all(DataQuery(stock_code="600519", start_year=2021))

    # result["tables"] 可直接传入 module_3_agent.run_agent_workflow()
    # 每条记录格式：{company, stock_code, period, metric, value, report_type, source}

数据源说明：
  - 关键财务指标 (indicators)：新浪财经 stock_financial_analysis_indicator
    DataFrame 格式：行=报告期，列=指标名（含单位），日期列 = '日期'
  - 三大财务报表 (income/balance/cashflow)：新浪财经 stock_financial_report_sina
    DataFrame 格式：行=报告期（末尾含几行元数据），列=科目名，日期列 = '报告日'
"""

import math
import re
from dataclasses import dataclass
from typing import Any

import pandas as pd

# pip install akshare
import akshare as ak

# ── 股票基础信息 ───────────────────────────────────────────────────────────────

# 常见 A 股股票代码 → 公司简称映射
STOCK_NAME_MAP: dict[str, str] = {
    "000001": "平安银行",
    "000002": "万科A",
    "000858": "五粮液",
    "002415": "海康威视",
    "002594": "比亚迪",
    "300015": "爱尔眼科",
    "300059": "东方财富",
    "300750": "宁德时代",
    "600000": "浦发银行",
    "600009": "上海机场",
    "600016": "民生银行",
    "600019": "宝钢股份",
    "600028": "中国石化",
    "600030": "中信证券",
    "600036": "招商银行",
    "600050": "中国联通",
    "600276": "恒瑞医药",
    "600309": "万华化学",
    "600519": "贵州茅台",
    "600690": "海尔智家",
    "600887": "伊利股份",
    "600900": "长江电力",
    "601012": "隆基绿能",
    "601088": "中国神华",
    "601166": "兴业银行",
    "601288": "农业银行",
    "601318": "中国平安",
    "601398": "工商银行",
    "601601": "中国太保",
    "601628": "中国人寿",
    "601857": "中国石油",
    "601888": "中国中免",
    "603259": "药明康德",
    "688041": "海光信息",
    "688599": "天合光能",
}

# 元数据行标识 — 新浪财报 DataFrame 末尾的几行，不是真实报告期
_SINA_METADATA_LABELS: frozenset[str] = frozenset(
    {"数据源", "是否审计", "公告日期", "币种", "类型", "更新日期"}
)

# 支持多种日期格式：
#   "2024-12-31"  (YYYY-MM-DD，新浪三大报表 date_value 可能格式)
#   "20241231"    (YYYYMMDD，新浪 API 另一种常见格式)
#   "2024/12/31"  (YYYY/MM/DD)
_DATE_PATTERNS = (
    re.compile(r"^\d{4}[-/]\d{2}[-/]\d{2}$"),   # YYYY-MM-DD / YYYY/MM/DD
    re.compile(r"^\d{8}$"),                        # YYYYMMDD
)


# ── 数据类 ────────────────────────────────────────────────────────────────────

@dataclass
class DataQuery:
    """财务数据查询参数。"""
    stock_code: str        # 6 位股票代码，如 "600519"
    start_year: int = 2021 # 历史数据起始年份（仅影响 indicators 接口）
    periods: int    = 8    # 每类数据最多返回的报告期数量


class FinanceDataError(RuntimeError):
    """所有数据源均失败时抛出。"""


# ── 核心客户端 ────────────────────────────────────────────────────────────────

class FinanceClient:
    """
    A 股财务数据获取客户端（基于 akshare）。

    无需认证，无状态，可直接实例化：

        client = FinanceClient()
        result = client.fetch_all(DataQuery(stock_code="600519"))

    注意事项：
      - 每次调用均发起真实 HTTP 请求，建议在测试时 Mock。
      - start_year 越早，indicators 接口请求次数越多（每年一次），速度越慢。
      - 三大报表接口（Sina）可能因股票类型不同而有少量字段差异，已做兼容处理。
    """

    # ── 公开接口 ──────────────────────────────────────────────────────────────

    def fetch_all(self, query: DataQuery) -> dict[str, Any]:
        """
        获取全部财务数据，返回 module_3_agent 兼容格式。

        逐一调用各子接口；若某接口失败则记录到 errors 字段继续，
        只有全部失败才抛出 FinanceDataError。

        Returns::

            {
                "source":     "akshare",
                "stock_code": "600519",
                "company":    "贵州茅台",
                "tables": [   # 直接传给 run_agent_workflow({"tables": ...})
                    {
                        "company":     "贵州茅台",
                        "stock_code":  "600519",
                        "period":      "2024-12-31",
                        "metric":      "净利润(万元)",
                        "value":       8623200.0,
                        "report_type": "indicators",
                        "source":      "akshare/sina",
                    },
                    ...
                ],
                "status": "ok" | "partial" | "failed",
                "errors": ["income: ..."],
            }
        """
        company = STOCK_NAME_MAP.get(query.stock_code, query.stock_code)
        tables:  list[dict[str, Any]] = []
        errors:  list[str]            = []

        _fetchers = [
            ("indicators", self.get_financial_indicators),
            ("income",     self.get_income_statement),
            ("balance",    self.get_balance_sheet),
            ("cashflow",   self.get_cash_flow),
        ]

        for label, fn in _fetchers:
            try:
                rows = fn(query)
                tables.extend(rows)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{label}: {exc}")

        if not tables and errors:
            raise FinanceDataError(f"所有数据源均失败: {'; '.join(errors)}")

        return {
            "source":     "akshare",
            "stock_code": query.stock_code,
            "company":    company,
            "tables":     tables,
            "status":     "ok" if not errors else "partial",
            "errors":     errors,
        }

    def get_financial_indicators(self, query: DataQuery) -> list[dict[str, Any]]:
        """
        关键财务指标时间序列（新浪财经）。

        akshare 接口：stock_financial_analysis_indicator(stock, start_year)
        返回格式：行=报告期，列=指标（含单位），日期列 = '日期'
        包含：每股指标、盈利能力、成长能力、财务风险、营运能力等 7 大类。
        """
        company = STOCK_NAME_MAP.get(query.stock_code, query.stock_code)
        df = ak.stock_financial_analysis_indicator(
            symbol=query.stock_code,        # v1.x 参数名为 symbol，不是 stock
            start_year=str(query.start_year),
        )
        return self._normalize_wide_df(
            df,
            period_col="日期",
            company=company,
            stock_code=query.stock_code,
            report_type="indicators",
            periods=query.periods,
            filter_metadata=False,
        )

    def get_income_statement(self, query: DataQuery) -> list[dict[str, Any]]:
        """
        利润表（新浪财经）。

        akshare 接口：stock_financial_report_sina(stock, symbol="利润表")
        返回格式：行=报告期+元数据行，列=科目，日期列 = '报告日'
        """
        return self._get_sina_statement(query, symbol="利润表", report_type="income")

    def get_balance_sheet(self, query: DataQuery) -> list[dict[str, Any]]:
        """
        资产负债表（新浪财经）。

        akshare 接口：stock_financial_report_sina(stock, symbol="资产负债表")
        """
        return self._get_sina_statement(query, symbol="资产负债表", report_type="balance")

    def get_cash_flow(self, query: DataQuery) -> list[dict[str, Any]]:
        """
        现金流量表（新浪财经）。

        akshare 接口：stock_financial_report_sina(stock, symbol="现金流量表")
        """
        return self._get_sina_statement(query, symbol="现金流量表", report_type="cashflow")

    # ── 内部方法 ──────────────────────────────────────────────────────────────

    def _get_sina_statement(
        self, query: DataQuery, symbol: str, report_type: str
    ) -> list[dict[str, Any]]:
        company     = STOCK_NAME_MAP.get(query.stock_code, query.stock_code)
        sina_symbol = _build_sina_symbol(query.stock_code)
        df = ak.stock_financial_report_sina(stock=sina_symbol, symbol=symbol)
        return self._normalize_wide_df(
            df,
            period_col="报告日",
            company=company,
            stock_code=query.stock_code,
            report_type=report_type,
            periods=query.periods,
            filter_metadata=True,  # Sina 报表末尾有元数据行，需过滤
        )

    @staticmethod
    def _normalize_wide_df(
        df: pd.DataFrame,
        period_col: str,
        company: str,
        stock_code: str,
        report_type: str,
        periods: int,
        filter_metadata: bool = False,
    ) -> list[dict[str, Any]]:
        """
        标准化宽格式 DataFrame → agent 兼容的 record 列表。

        宽格式：行 = 报告期，第一个非索引列 = 日期，其余列 = 财务指标。
        输出每条 record：{company, stock_code, period, metric, value, report_type, source}
        跳过 NaN / 无穷 / 非数值的指标值，保持输出干净。
        """
        if df is None or df.empty:
            return []

        df = df.copy()
        if period_col not in df.columns:
            return []

        # 1. 过滤元数据行（新浪报表特有：末尾几行不是真实报告期）
        if filter_metadata:
            df = df[df[period_col].apply(
                lambda x: _is_valid_period(str(x))
            )]

        if df.empty:
            return []

        # 2. 排序：最新报告期在前；去重；取最近 N 期
        df = (
            df.assign(**{period_col: df[period_col].astype(str)})
              .sort_values(period_col, ascending=False)
              .drop_duplicates(subset=[period_col])
              .head(periods)
        )

        # 3. 逐行转换
        metric_cols = [c for c in df.columns if c != period_col]
        records: list[dict[str, Any]] = []

        for _, row in df.iterrows():
            period = _normalize_period(str(row[period_col]))
            for col in metric_cols:
                value = _coerce_float(row.get(col))
                if value is None:
                    continue
                records.append({
                    "company":     company,
                    "stock_code":  stock_code,
                    "period":      period,
                    "metric":      str(col).strip(),
                    "value":       value,
                    "report_type": report_type,
                    "source":      "akshare/sina",
                })

        return records


# ── 辅助函数 ──────────────────────────────────────────────────────────────────

def _build_sina_symbol(stock_code: str) -> str:
    """
    构造新浪财经股票代码格式。

    上交所（6/9 开头）→ "sh600519"
    深交所 / 北交所（其余）→ "sz000001"
    """
    code   = stock_code.strip()
    prefix = "sh" if code.startswith(("6", "9")) else "sz"
    return f"{prefix}{code}"


def _is_valid_period(s: str) -> bool:
    """
    判断字符串是否为有效的财务报告期日期。

    支持格式：
      - "2024-12-31"  (YYYY-MM-DD)
      - "20241231"    (YYYYMMDD，新浪 API 常用)
      - "2024/12/31"  (YYYY/MM/DD)
    """
    s = s.strip()
    return any(pat.match(s) for pat in _DATE_PATTERNS)


def _normalize_period(s: str) -> str:
    """
    将任意支持的日期格式统一转换为 "YYYY-MM-DD"。

    "20241231" → "2024-12-31"
    "2024-12-31" → "2024-12-31"（不变）
    其他格式：取前 10 字符（兜底）。
    """
    s = s.strip()
    if re.match(r"^\d{8}$", s):
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return s[:10]


def _coerce_float(raw: Any) -> float | None:
    """
    将 DataFrame 单元格值安全地转换为 Python float。

    返回 None 的情形：
      - None / pd.NaT / pd.NA
      - NaN 或 Inf
      - 无法转换为数值的字符串
    """
    if raw is None:
        return None
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return None
    if math.isnan(v) or math.isinf(v):
        return None
    return v
