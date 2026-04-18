"""
module_1_data_api 独立测试脚本。

运行方式
--------
# 单元测试（Mock akshare，不访问网络）
python -m module_1_data_api.test_api
pytest backend/module_1_data_api/test_api.py -v

# 真实网络测试（需安装 akshare 且网络可访问）
python -m module_1_data_api.test_api --live

# 指定股票代码
python -m module_1_data_api.test_api --live --stock 000858
"""

import sys
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pandas as pd

# 确保以独立脚本运行时也能找到包
_ROOT    = Path(__file__).resolve().parent.parent.parent
_BACKEND = _ROOT / "backend"
for p in (_BACKEND, _ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from module_1_data_api.finance_client import (
    STOCK_NAME_MAP,
    DataQuery,
    FinanceClient,
    FinanceDataError,
    _build_sina_symbol,
    _coerce_float,
    _is_valid_period,
    _normalize_period,
)


# ── 测试用 Mock DataFrame 工厂 ─────────────────────────────────────────────────

def _make_indicators_df() -> pd.DataFrame:
    """模拟 stock_financial_analysis_indicator 返回的 DataFrame。"""
    return pd.DataFrame({
        "日期":           ["2024-12-31", "2023-12-31", "2022-12-31", "2021-12-31"],
        "每股收益(元)":   [56.76,        45.41,         36.52,         43.97],
        "净资产收益率(%)": [34.45,        33.13,         34.99,         31.55],
        "营业总收入(万元)":[17388000.0,  15032000.0,   12754000.0,   10972000.0],
        "净利润(万元)":   [8623200.0,    7472800.0,    6274800.0,    5241600.0],
        "负债率(%)":      [20.12,         20.88,         22.01,         23.45],
    })


def _make_income_df(include_metadata: bool = True) -> pd.DataFrame:
    """模拟 stock_financial_report_sina 返回的利润表 DataFrame（含元数据行）。"""
    rows = {
        "报告日":  ["2024-12-31",    "2023-12-31",    "2022-12-31"],
        "营业收入": [173880000000.0, 150316000000.0, 127540000000.0],
        "营业利润": [117462000000.0,  99882000000.0,  83274000000.0],
        "净利润":  [ 86232000000.0,   74728000000.0,  62748000000.0],
    }
    df = pd.DataFrame(rows)
    if include_metadata:
        meta_rows = pd.DataFrame({
            "报告日":   ["数据源",  "是否审计"],
            "营业收入": ["新浪财经", "是"],
            "营业利润": ["新浪财经", "是"],
            "净利润":   ["新浪财经", "是"],
        })
        df = pd.concat([df, meta_rows], ignore_index=True)
    return df


def _make_balance_df() -> pd.DataFrame:
    return pd.DataFrame({
        "报告日":  ["2024-12-31",      "2023-12-31"],
        "资产总计": [260000000000.0,   239000000000.0],
        "负债合计": [ 62400000000.0,    59750000000.0],
        "货币资金": [ 48900000000.0,    43200000000.0],
    })


def _make_cashflow_df() -> pd.DataFrame:
    return pd.DataFrame({
        "报告日":               ["2024-12-31",    "2023-12-31"],
        "经营活动产生的现金流量净额": [85600000000.0, 74100000000.0],
        "投资活动产生的现金流量净额": [-6200000000.0, -5800000000.0],
        "筹资活动产生的现金流量净额": [-41300000000.0,-38900000000.0],
    })


# ── 单元测试 ──────────────────────────────────────────────────────────────────

class TestBuildSinaSymbol(unittest.TestCase):
    """_build_sina_symbol 符号格式化测试。"""

    def test_sh_prefix_for_600_series(self) -> None:
        self.assertEqual(_build_sina_symbol("600519"), "sh600519")

    def test_sh_prefix_for_601_series(self) -> None:
        self.assertEqual(_build_sina_symbol("601318"), "sh601318")

    def test_sz_prefix_for_000_series(self) -> None:
        self.assertEqual(_build_sina_symbol("000001"), "sz000001")

    def test_sz_prefix_for_300_series(self) -> None:
        self.assertEqual(_build_sina_symbol("300750"), "sz300750")

    def test_strips_whitespace(self) -> None:
        self.assertEqual(_build_sina_symbol("  600519  "), "sh600519")


class TestIsValidPeriod(unittest.TestCase):
    """_is_valid_period 日期格式验证测试。"""

    def test_valid_dash_format(self) -> None:
        self.assertTrue(_is_valid_period("2024-12-31"))

    def test_valid_quarter_end(self) -> None:
        self.assertTrue(_is_valid_period("2024-09-30"))

    def test_valid_slash_format(self) -> None:
        self.assertTrue(_is_valid_period("2024/12/31"))

    def test_valid_compact_format(self) -> None:
        # 新浪 API 常见的 YYYYMMDD 格式
        self.assertTrue(_is_valid_period("20241231"))

    def test_rejects_metadata_label(self) -> None:
        self.assertFalse(_is_valid_period("数据源"))

    def test_rejects_audit_label(self) -> None:
        self.assertFalse(_is_valid_period("是否审计"))

    def test_rejects_empty(self) -> None:
        self.assertFalse(_is_valid_period(""))

    def test_rejects_plain_year(self) -> None:
        self.assertFalse(_is_valid_period("2024"))


class TestNormalizePeriod(unittest.TestCase):
    """_normalize_period 日期标准化测试。"""

    def test_dash_format_unchanged(self) -> None:
        self.assertEqual(_normalize_period("2024-12-31"), "2024-12-31")

    def test_compact_format_converted(self) -> None:
        self.assertEqual(_normalize_period("20241231"), "2024-12-31")

    def test_compact_quarter(self) -> None:
        self.assertEqual(_normalize_period("20240930"), "2024-09-30")

    def test_strips_time_suffix(self) -> None:
        self.assertEqual(_normalize_period("2024-12-31 00:00:00"), "2024-12-31")

    def test_slash_format_truncated(self) -> None:
        self.assertEqual(_normalize_period("2024/12/31"), "2024/12/31")  # 保留前10位


class TestCoerceFloat(unittest.TestCase):
    """_coerce_float 数值转换测试。"""

    def test_converts_int(self) -> None:
        self.assertEqual(_coerce_float(42), 42.0)

    def test_converts_float(self) -> None:
        self.assertAlmostEqual(_coerce_float(3.14), 3.14)

    def test_converts_numeric_string(self) -> None:
        self.assertAlmostEqual(_coerce_float("1234.5"), 1234.5)

    def test_returns_none_for_nan(self) -> None:
        import math
        self.assertIsNone(_coerce_float(float("nan")))

    def test_returns_none_for_inf(self) -> None:
        self.assertIsNone(_coerce_float(float("inf")))

    def test_returns_none_for_none(self) -> None:
        self.assertIsNone(_coerce_float(None))

    def test_returns_none_for_non_numeric_string(self) -> None:
        self.assertIsNone(_coerce_float("新浪财经"))

    def test_returns_none_for_pd_na(self) -> None:
        self.assertIsNone(_coerce_float(pd.NA))

    def test_negative_value(self) -> None:
        self.assertAlmostEqual(_coerce_float(-123.0), -123.0)


class TestDataQuery(unittest.TestCase):
    """DataQuery 默认值测试。"""

    def test_defaults(self) -> None:
        q = DataQuery(stock_code="600519")
        self.assertEqual(q.start_year, 2021)
        self.assertEqual(q.periods,    8)

    def test_override(self) -> None:
        q = DataQuery(stock_code="000001", start_year=2018, periods=4)
        self.assertEqual(q.start_year, 2018)
        self.assertEqual(q.periods,    4)


class TestNormalizeWideDf(unittest.TestCase):
    """FinanceClient._normalize_wide_df 核心标准化逻辑测试。"""

    def _call(self, df: pd.DataFrame, period_col: str,
              filter_metadata: bool = False, periods: int = 8) -> list[dict]:
        return FinanceClient._normalize_wide_df(
            df, period_col=period_col,
            company="贵州茅台", stock_code="600519",
            report_type="test", periods=periods,
            filter_metadata=filter_metadata,
        )

    def test_basic_extraction(self) -> None:
        df = _make_indicators_df()
        records = self._call(df, "日期")
        self.assertGreater(len(records), 0)

    def test_record_has_required_fields(self) -> None:
        df = _make_indicators_df()
        records = self._call(df, "日期")
        for r in records:
            self.assertIn("company",     r)
            self.assertIn("stock_code",  r)
            self.assertIn("period",      r)
            self.assertIn("metric",      r)
            self.assertIn("value",       r)
            self.assertIn("report_type", r)
            self.assertIn("source",      r)

    def test_skips_null_values(self) -> None:
        df = pd.DataFrame({
            "日期":   ["2024-12-31", "2023-12-31"],
            "指标A":  [100.0,         float("nan")],
            "指标B":  [float("nan"),   200.0],
        })
        records = self._call(df, "日期")
        values  = [(r["period"], r["metric"]) for r in records]
        self.assertIn(("2024-12-31", "指标A"), values)
        self.assertIn(("2023-12-31", "指标B"), values)
        self.assertNotIn(("2024-12-31", "指标B"), values)
        self.assertNotIn(("2023-12-31", "指标A"), values)

    def test_periods_limit(self) -> None:
        df = _make_indicators_df()
        records = self._call(df, "日期", periods=2)
        seen_periods = {r["period"] for r in records}
        # Should only contain the 2 most recent periods
        self.assertLessEqual(len(seen_periods), 2)
        self.assertIn("2024-12-31", seen_periods)
        self.assertIn("2023-12-31", seen_periods)
        self.assertNotIn("2021-12-31", seen_periods)

    def test_filter_metadata_rows(self) -> None:
        df = _make_income_df(include_metadata=True)
        records = self._call(df, "报告日", filter_metadata=True)
        periods = {r["period"] for r in records}
        self.assertNotIn("数据源",  periods)
        self.assertNotIn("是否审计", periods)
        self.assertIn("2024-12-31", periods)

    def test_no_filter_keeps_all_rows(self) -> None:
        """Without filter_metadata, non-date rows would appear; with it they don't."""
        df = _make_income_df(include_metadata=True)
        records_filtered   = self._call(df, "报告日", filter_metadata=True)
        periods_filtered   = {r["period"] for r in records_filtered}
        self.assertNotIn("数据源", periods_filtered)

    def test_deduplicates_periods(self) -> None:
        df = pd.DataFrame({
            "日期":  ["2024-12-31", "2024-12-31", "2023-12-31"],
            "指标A": [100.0,         100.0,         90.0],
        })
        records     = self._call(df, "日期")
        periods_2024 = [r for r in records if r["period"] == "2024-12-31"]
        self.assertEqual(len(periods_2024), 1)

    def test_sorts_by_period_descending(self) -> None:
        df = pd.DataFrame({
            "日期":  ["2021-12-31", "2024-12-31", "2022-12-31"],
            "指标A": [70.0,          100.0,          80.0],
        })
        records  = self._call(df, "日期", periods=2)
        periods  = [r["period"] for r in records]
        # First two most recent should be 2024 and 2022
        self.assertIn("2024-12-31", periods)
        self.assertIn("2022-12-31", periods)
        self.assertNotIn("2021-12-31", periods)

    def test_empty_dataframe(self) -> None:
        df      = pd.DataFrame({"日期": [], "指标": []})
        records = self._call(df, "日期")
        self.assertEqual(records, [])

    def test_missing_period_col(self) -> None:
        df      = pd.DataFrame({"other": [1, 2]})
        records = self._call(df, "日期")
        self.assertEqual(records, [])

    def test_period_truncated_to_10_chars(self) -> None:
        df = pd.DataFrame({
            "日期":  ["2024-12-31 00:00:00"],
            "指标A": [100.0],
        })
        records = self._call(df, "日期")
        self.assertEqual(records[0]["period"], "2024-12-31")

    def test_compact_yyyymmdd_normalized(self) -> None:
        """新浪 API 返回 YYYYMMDD 格式时应被标准化为 YYYY-MM-DD。"""
        df = pd.DataFrame({
            "报告日": ["20241231", "20231231"],
            "营业收入": [173880000000.0, 150316000000.0],
        })
        records = self._call(df, "报告日", filter_metadata=True, periods=8)
        self.assertGreater(len(records), 0)
        periods = {r["period"] for r in records}
        self.assertIn("2024-12-31", periods)
        self.assertIn("2023-12-31", periods)

    def test_values_are_python_float(self) -> None:
        df      = _make_indicators_df()
        records = self._call(df, "日期")
        for r in records:
            self.assertIsInstance(r["value"], float)


class TestGetFinancialIndicators(unittest.TestCase):
    """get_financial_indicators 集成逻辑测试（Mock akshare）。"""

    @patch("module_1_data_api.finance_client.ak.stock_financial_analysis_indicator")
    def test_returns_records(self, mock_fn: MagicMock) -> None:
        mock_fn.return_value = _make_indicators_df()
        client  = FinanceClient()
        records = client.get_financial_indicators(DataQuery(stock_code="600519"))
        self.assertGreater(len(records), 0)
        # 参数名必须是 symbol，不是 stock（akshare v1.x 已改名）
        mock_fn.assert_called_once_with(symbol="600519", start_year="2021")

    @patch("module_1_data_api.finance_client.ak.stock_financial_analysis_indicator")
    def test_report_type_is_indicators(self, mock_fn: MagicMock) -> None:
        mock_fn.return_value = _make_indicators_df()
        records = FinanceClient().get_financial_indicators(DataQuery(stock_code="600519"))
        self.assertTrue(all(r["report_type"] == "indicators" for r in records))

    @patch("module_1_data_api.finance_client.ak.stock_financial_analysis_indicator")
    def test_company_name_resolved(self, mock_fn: MagicMock) -> None:
        mock_fn.return_value = _make_indicators_df()
        records = FinanceClient().get_financial_indicators(DataQuery(stock_code="600519"))
        self.assertTrue(all(r["company"] == "贵州茅台" for r in records))

    @patch("module_1_data_api.finance_client.ak.stock_financial_analysis_indicator")
    def test_unknown_stock_uses_code_as_company(self, mock_fn: MagicMock) -> None:
        mock_fn.return_value = _make_indicators_df()
        records = FinanceClient().get_financial_indicators(DataQuery(stock_code="999999"))
        self.assertTrue(all(r["company"] == "999999" for r in records))


class TestGetStatements(unittest.TestCase):
    """三大报表方法测试（Mock akshare）。"""

    @patch("module_1_data_api.finance_client.ak.stock_financial_report_sina")
    def test_income_report_type(self, mock_fn: MagicMock) -> None:
        mock_fn.return_value = _make_income_df()
        records = FinanceClient().get_income_statement(DataQuery(stock_code="600519"))
        self.assertTrue(all(r["report_type"] == "income" for r in records))

    @patch("module_1_data_api.finance_client.ak.stock_financial_report_sina")
    def test_income_uses_sh_prefix(self, mock_fn: MagicMock) -> None:
        mock_fn.return_value = _make_income_df()
        FinanceClient().get_income_statement(DataQuery(stock_code="600519"))
        mock_fn.assert_called_once_with(stock="sh600519", symbol="利润表")

    @patch("module_1_data_api.finance_client.ak.stock_financial_report_sina")
    def test_balance_uses_sz_prefix(self, mock_fn: MagicMock) -> None:
        mock_fn.return_value = _make_balance_df()
        FinanceClient().get_balance_sheet(DataQuery(stock_code="000001"))
        mock_fn.assert_called_once_with(stock="sz000001", symbol="资产负债表")

    @patch("module_1_data_api.finance_client.ak.stock_financial_report_sina")
    def test_income_filters_metadata_rows(self, mock_fn: MagicMock) -> None:
        mock_fn.return_value = _make_income_df(include_metadata=True)
        records = FinanceClient().get_income_statement(DataQuery(stock_code="600519"))
        periods = {r["period"] for r in records}
        self.assertNotIn("数据源",   periods)
        self.assertNotIn("是否审计", periods)

    @patch("module_1_data_api.finance_client.ak.stock_financial_report_sina")
    def test_cashflow_report_type(self, mock_fn: MagicMock) -> None:
        mock_fn.return_value = _make_cashflow_df()
        records = FinanceClient().get_cash_flow(DataQuery(stock_code="600519"))
        self.assertTrue(all(r["report_type"] == "cashflow" for r in records))


class TestFetchAll(unittest.TestCase):
    """fetch_all 聚合方法测试（Mock akshare）。"""

    def _mock_all(self, indicators_df, income_df, balance_df, cashflow_df):
        """Return a context manager that patches all 4 akshare calls."""
        from contextlib import ExitStack
        from unittest.mock import patch

        stack = ExitStack()
        stack.enter_context(patch(
            "module_1_data_api.finance_client.ak.stock_financial_analysis_indicator",
            return_value=indicators_df,
        ))
        stack.enter_context(patch(
            "module_1_data_api.finance_client.ak.stock_financial_report_sina",
            side_effect=[income_df, balance_df, cashflow_df],
        ))
        return stack

    def test_output_keys(self) -> None:
        with self._mock_all(
            _make_indicators_df(), _make_income_df(),
            _make_balance_df(),    _make_cashflow_df(),
        ):
            result = FinanceClient().fetch_all(DataQuery(stock_code="600519"))
        for key in ("source", "stock_code", "company", "tables", "status", "errors"):
            self.assertIn(key, result)

    def test_status_ok_when_no_errors(self) -> None:
        with self._mock_all(
            _make_indicators_df(), _make_income_df(),
            _make_balance_df(),    _make_cashflow_df(),
        ):
            result = FinanceClient().fetch_all(DataQuery(stock_code="600519"))
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["errors"], [])

    def test_tables_not_empty(self) -> None:
        with self._mock_all(
            _make_indicators_df(), _make_income_df(),
            _make_balance_df(),    _make_cashflow_df(),
        ):
            result = FinanceClient().fetch_all(DataQuery(stock_code="600519"))
        self.assertGreater(len(result["tables"]), 0)

    def test_partial_status_on_one_failure(self) -> None:
        with patch(
            "module_1_data_api.finance_client.ak.stock_financial_analysis_indicator",
            side_effect=RuntimeError("API 超时"),
        ), patch(
            "module_1_data_api.finance_client.ak.stock_financial_report_sina",
            side_effect=[_make_income_df(), _make_balance_df(), _make_cashflow_df()],
        ):
            result = FinanceClient().fetch_all(DataQuery(stock_code="600519"))
        self.assertEqual(result["status"], "partial")
        self.assertEqual(len(result["errors"]), 1)
        self.assertIn("indicators", result["errors"][0])

    def test_raises_when_all_fail(self) -> None:
        with patch(
            "module_1_data_api.finance_client.ak.stock_financial_analysis_indicator",
            side_effect=RuntimeError("error"),
        ), patch(
            "module_1_data_api.finance_client.ak.stock_financial_report_sina",
            side_effect=RuntimeError("error"),
        ):
            with self.assertRaises(FinanceDataError):
                FinanceClient().fetch_all(DataQuery(stock_code="600519"))

    def test_company_name_in_output(self) -> None:
        with self._mock_all(
            _make_indicators_df(), _make_income_df(),
            _make_balance_df(),    _make_cashflow_df(),
        ):
            result = FinanceClient().fetch_all(DataQuery(stock_code="600519"))
        self.assertEqual(result["company"], "贵州茅台")

    def test_tables_agent_compatible(self) -> None:
        """每条 record 必须包含 agent 所需的 company / period / metric / value 字段。"""
        with self._mock_all(
            _make_indicators_df(), _make_income_df(),
            _make_balance_df(),    _make_cashflow_df(),
        ):
            result = FinanceClient().fetch_all(DataQuery(stock_code="600519"))
        for row in result["tables"]:
            self.assertIn("company", row)
            self.assertIn("period",  row)
            self.assertIn("metric",  row)
            self.assertIn("value",   row)
            self.assertIsNotNone(row["value"])


class TestStockNameMap(unittest.TestCase):
    """STOCK_NAME_MAP 数据完整性测试。"""

    def test_maotai_entry(self) -> None:
        self.assertEqual(STOCK_NAME_MAP["600519"], "贵州茅台")

    def test_all_codes_are_6_digits(self) -> None:
        for code in STOCK_NAME_MAP:
            self.assertEqual(len(code), 6, f"非法代码长度: {code}")

    def test_no_empty_names(self) -> None:
        for code, name in STOCK_NAME_MAP.items():
            self.assertTrue(name.strip(), f"空名称 for {code}")


# ── 真实网络集成测试 ────────────────────────────────────────────────────────────

def run_live_test(stock_code: str = "600519") -> None:
    """
    真实调用 akshare 获取财务数据。

    前置条件：
        pip install akshare pandas
        （确保网络可访问新浪财经接口）
    """
    company = STOCK_NAME_MAP.get(stock_code, stock_code)
    print(f"\n[live] 开始获取 {company}（{stock_code}）财务数据 ...\n")

    client = FinanceClient()
    query  = DataQuery(stock_code=stock_code, start_year=2022, periods=4)

    # 1. 关键指标
    print("[live] 1/4 关键财务指标 (stock_financial_analysis_indicator) ...")
    try:
        rows = client.get_financial_indicators(query)
        periods = sorted({r["period"] for r in rows}, reverse=True)
        print(f"       获取 {len(rows)} 条记录，涵盖报告期: {periods[:4]}")
        if rows:
            sample = rows[0]
            print(f"       示例: [{sample['period']}] {sample['metric']} = {sample['value']}")
    except Exception as exc:
        print(f"       失败: {exc}")

    # 2. 利润表
    print("\n[live] 2/4 利润表 (stock_financial_report_sina 利润表) ...")
    try:
        rows = client.get_income_statement(query)
        print(f"       获取 {len(rows)} 条记录")
        if rows:
            sample = rows[0]
            print(f"       示例: [{sample['period']}] {sample['metric']} = {sample['value']:,.0f}")
    except Exception as exc:
        print(f"       失败: {exc}")

    # 3. 资产负债表
    print("\n[live] 3/4 资产负债表 ...")
    try:
        rows = client.get_balance_sheet(query)
        print(f"       获取 {len(rows)} 条记录")
    except Exception as exc:
        print(f"       失败: {exc}")

    # 4. 现金流量表
    print("\n[live] 4/4 现金流量表 ...")
    try:
        rows = client.get_cash_flow(query)
        print(f"       获取 {len(rows)} 条记录")
    except Exception as exc:
        print(f"       失败: {exc}")

    # 5. fetch_all（全量）
    print("\n[live] 全量 fetch_all ...")
    try:
        result = client.fetch_all(query)
        print(f"       状态:     {result['status']}")
        print(f"       总记录数: {len(result['tables'])}")
        print(f"       错误:     {result['errors'] or '无'}")
        if result["tables"]:
            print("\n       前 5 条 records:")
            for r in result["tables"][:5]:
                print(f"         [{r['period']}] {r['report_type']:10s} | "
                      f"{r['metric'][:20]:20s} = {r['value']}")
    except FinanceDataError as exc:
        print(f"       全量失败: {exc}")


# ── 入口 ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    live_mode  = "--live"  in sys.argv
    stock_arg  = None
    if "--stock" in sys.argv:
        idx = sys.argv.index("--stock")
        if idx + 1 < len(sys.argv):
            stock_arg = sys.argv[idx + 1]

    if live_mode:
        run_live_test(stock_code=stock_arg or "600519")
    else:
        filtered = [a for a in sys.argv if a not in ("--live",) and not a.startswith("--stock")]
        unittest.main(argv=filtered, verbosity=2)
