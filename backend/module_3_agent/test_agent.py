"""
module_3_agent 独立测试脚本。

运行方式
--------
# 单元测试（Mock LLM，不访问网络 / 不需要 API Key）
python -m module_3_agent.test_agent
pytest backend/module_3_agent/test_agent.py -v

# 真实 LLM 测试（需设置 LLM_API_KEY 环境变量）
python -m module_3_agent.test_agent --live

# 指定股票代码（live 模式下用 akshare 拉真实数据）
python -m module_3_agent.test_agent --live --stock 000858

# 只测试 Prompt 构建（不调用 LLM）
python -m module_3_agent.test_agent --prompt-only
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

# ── 路径修复：支持作为独立脚本运行 ────────────────────────────────────────────
_ROOT    = Path(__file__).resolve().parent.parent.parent
_BACKEND = _ROOT / "backend"
for _p in (_BACKEND, _ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from module_3_agent.entry import (
    AgentConfig,
    AgentWorkflowError,
    run_agent_workflow,
)
from module_3_agent.financial_agent import (
    FinancialAgent,
    LLMCallError,
    LLMConfig,
    LLMConfigError,
    _fmt,
    _parse_llm_response,
)

# ── 测试用固定数据 ────────────────────────────────────────────────────────────

_DEMO_COMPARISONS: list[dict[str, Any]] = [
    {
        "company":        "贵州茅台",
        "metric":         "营业总收入(万元)",
        "baseline_period": "2023-12-31",
        "target_period":   "2024-12-31",
        "baseline_value":  15032000.0,
        "target_value":    17388000.0,
        "delta":            2356000.0,
        "change_ratio":     0.1567,
    },
    {
        "company":        "贵州茅台",
        "metric":         "净利润(万元)",
        "baseline_period": "2023-12-31",
        "target_period":   "2024-12-31",
        "baseline_value":  7472800.0,
        "target_value":    8623200.0,
        "delta":           1150400.0,
        "change_ratio":    0.1540,
    },
    {
        "company":        "贵州茅台",
        "metric":         "净资产收益率(%)",
        "baseline_period": "2023-12-31",
        "target_period":   "2024-12-31",
        "baseline_value":  33.13,
        "target_value":    34.45,
        "delta":            1.32,
        "change_ratio":     0.0398,
    },
    {
        "company":        "贵州茅台",
        "metric":         "每股收益(元)",
        "baseline_period": "2023-12-31",
        "target_period":   "2024-12-31",
        "baseline_value":  45.41,
        "target_value":    56.76,
        "delta":           11.35,
        "change_ratio":    0.2499,
    },
]

_DEMO_TABLES: list[dict[str, Any]] = [
    {"company": "贵州茅台", "stock_code": "600519", "period": "2024-12-31", "metric": "营业总收入(万元)",  "value": 17388000.0},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2023-12-31", "metric": "营业总收入(万元)",  "value": 15032000.0},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2024-12-31", "metric": "净利润(万元)",       "value":  8623200.0},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2023-12-31", "metric": "净利润(万元)",       "value":  7472800.0},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2024-12-31", "metric": "净资产收益率(%)",    "value":      34.45},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2023-12-31", "metric": "净资产收益率(%)",    "value":      33.13},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2024-12-31", "metric": "每股收益(元)",       "value":      56.76},
    {"company": "贵州茅台", "stock_code": "600519", "period": "2023-12-31", "metric": "每股收益(元)",       "value":      45.41},
]

_MOCK_LLM_JSON = """{
  "summary": "贵州茅台2024年财务表现优异，营业收入与净利润均实现稳健增长，盈利能力持续领先行业。",
  "highlights": [
    "营业总收入同比增长15.67%，增速显著",
    "净利润同比增长15.40%，盈利质量高",
    "净资产收益率34.45%，远超行业均值",
    "每股收益56.76元，创历史新高"
  ],
  "risks": [
    "高估值背景下增速放缓可能引发回调压力",
    "消费景气度下行对高端白酒需求存在不确定性"
  ],
  "recommendations": [
    "核心仓位长期持有，关注分红回报",
    "短期波动可逢低分批加仓，控制仓位比例"
  ],
  "rating": "A"
}"""


# ── 单元测试 ──────────────────────────────────────────────────────────────────

class TestFmtHelper(unittest.TestCase):
    """_fmt() 数值格式化辅助函数。"""

    def test_billions(self) -> None:
        self.assertEqual(_fmt(17_388_000_000.0), "173.88 亿")

    def test_ten_thousands(self) -> None:
        self.assertEqual(_fmt(17388000.0), "1738.80 万")

    def test_small_value(self) -> None:
        result = _fmt(34.45)
        self.assertIn("34.45", result)

    def test_none(self) -> None:
        self.assertEqual(_fmt(None), "N/A")

    def test_negative(self) -> None:
        result = _fmt(-5_0000.0)
        self.assertIn("-", result)


class TestParseLLMResponse(unittest.TestCase):
    """_parse_llm_response() 容错解析。"""

    def test_clean_json(self) -> None:
        result = _parse_llm_response(_MOCK_LLM_JSON)
        self.assertEqual(result["rating"], "A")
        self.assertIn("营业总收入", result["highlights"][0])
        self.assertIsInstance(result["risks"], list)
        self.assertIsInstance(result["recommendations"], list)

    def test_markdown_wrapped(self) -> None:
        wrapped = f"```json\n{_MOCK_LLM_JSON}\n```"
        result = _parse_llm_response(wrapped)
        self.assertEqual(result["rating"], "A")

    def test_json_with_preamble(self) -> None:
        text = f"以下是财务报告：\n{_MOCK_LLM_JSON}\n感谢。"
        result = _parse_llm_response(text)
        self.assertEqual(result["rating"], "A")

    def test_invalid_json_returns_empty_template(self) -> None:
        result = _parse_llm_response("这完全不是 JSON")
        self.assertEqual(result["rating"], "N/A")
        self.assertEqual(result["summary"], "")
        self.assertIsInstance(result["highlights"], list)


class TestLLMConfig(unittest.TestCase):
    """LLMConfig 配置读取。"""

    def test_from_env_missing_key_raises(self) -> None:
        with patch.dict("os.environ", {}, clear=True):
            # 确保两个 Key 都不存在
            import os
            os.environ.pop("LLM_API_KEY",    None)
            os.environ.pop("OPENAI_API_KEY", None)
            with self.assertRaises(LLMConfigError):
                LLMConfig.from_env()

    def test_from_env_reads_llm_api_key(self) -> None:
        with patch.dict("os.environ", {"LLM_API_KEY": "test-key-123"}):
            cfg = LLMConfig.from_env()
            self.assertEqual(cfg.api_key, "test-key-123")

    def test_from_env_reads_openai_api_key_fallback(self) -> None:
        with patch.dict(
            "os.environ",
            {"OPENAI_API_KEY": "sk-fallback"},
            clear=False,
        ):
            import os
            os.environ.pop("LLM_API_KEY", None)
            cfg = LLMConfig.from_env()
            self.assertEqual(cfg.api_key, "sk-fallback")

    def test_from_env_reads_custom_model_and_base_url(self) -> None:
        env = {
            "LLM_API_KEY":  "key",
            "LLM_MODEL":    "deepseek-chat",
            "LLM_BASE_URL": "https://api.deepseek.com/v1",
        }
        with patch.dict("os.environ", env):
            cfg = LLMConfig.from_env()
            self.assertEqual(cfg.model,    "deepseek-chat")
            self.assertEqual(cfg.base_url, "https://api.deepseek.com/v1")


class TestFinancialAgentMocked(unittest.TestCase):
    """FinancialAgent 单元测试（Mock httpx，不访问网络）。"""

    def _make_agent(self) -> FinancialAgent:
        cfg = LLMConfig(api_key="mock-key", model="gpt-4o-mini")
        return FinancialAgent(cfg)

    def _mock_http_response(self, content: str) -> MagicMock:
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": content}}]
        }
        mock_resp.raise_for_status = MagicMock()
        return mock_resp

    def test_generate_report_returns_structured_dict(self) -> None:
        agent = self._make_agent()
        mock_resp = self._mock_http_response(_MOCK_LLM_JSON)

        with patch("httpx.Client") as mock_client_cls:
            mock_client_cls.return_value.__enter__ = MagicMock(return_value=MagicMock(
                post=MagicMock(return_value=mock_resp)
            ))
            mock_client_cls.return_value.__exit__ = MagicMock(return_value=False)

            report = agent.generate_report(
                comparisons=_DEMO_COMPARISONS,
                company="贵州茅台",
                stock_code="600519",
            )

        self.assertEqual(report["status"],     "ok")
        self.assertEqual(report["company"],    "贵州茅台")
        self.assertEqual(report["stock_code"], "600519")
        self.assertEqual(report["rating"],     "A")
        self.assertIsInstance(report["highlights"],      list)
        self.assertIsInstance(report["risks"],           list)
        self.assertIsInstance(report["recommendations"], list)
        self.assertGreater(len(report["highlights"]), 0)
        self.assertIsNone(report["error"])

    def test_generate_report_empty_comparisons(self) -> None:
        agent = self._make_agent()
        report = agent.generate_report(comparisons=[], company="测试", stock_code="000000")
        self.assertEqual(report["status"], "failed")
        self.assertIn("无对比数据", report["error"])

    def test_generate_report_llm_http_error(self) -> None:
        agent = self._make_agent()
        mock_resp = MagicMock()
        mock_resp.raise_for_status.side_effect = Exception("connection refused")

        with patch("httpx.Client") as mock_client_cls:
            mock_client_cls.return_value.__enter__ = MagicMock(return_value=MagicMock(
                post=MagicMock(side_effect=Exception("network error"))
            ))
            mock_client_cls.return_value.__exit__ = MagicMock(return_value=False)

            report = agent.generate_report(
                comparisons=_DEMO_COMPARISONS,
                company="贵州茅台",
                stock_code="600519",
            )

        self.assertEqual(report["status"], "failed")
        self.assertIsNotNone(report["error"])

    def test_prompt_contains_key_metrics(self) -> None:
        """验证 User Prompt 包含关键指标信息。"""
        prompt = FinancialAgent._build_user_prompt(
            _DEMO_COMPARISONS, "贵州茅台", "600519"
        )
        self.assertIn("贵州茅台", prompt)
        self.assertIn("净利润", prompt)
        self.assertIn("2024-12-31", prompt)
        self.assertIn("15.40%", prompt)    # change_ratio 展示
        self.assertIn("1738.80 万", prompt)  # _fmt 格式化验证


class TestRunAgentWorkflowWithLLM(unittest.TestCase):
    """run_agent_workflow() 集成测试（含 LLM 可选路径）。"""

    def test_workflow_without_llm(self) -> None:
        result = run_agent_workflow({"tables": _DEMO_TABLES})
        self.assertEqual(result["status"],       "ok")
        self.assertEqual(result["valid_records"], len(_DEMO_TABLES))
        self.assertIsNone(result["report"])   # 未传 llm_config，report 应为 None
        self.assertGreater(len(result["comparisons"]), 0)

    def test_workflow_with_mocked_llm(self) -> None:
        cfg = LLMConfig(api_key="mock-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": _MOCK_LLM_JSON}}]
        }
        mock_resp.raise_for_status = MagicMock()

        with patch("httpx.Client") as mock_client_cls:
            mock_client_cls.return_value.__enter__ = MagicMock(return_value=MagicMock(
                post=MagicMock(return_value=mock_resp)
            ))
            mock_client_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = run_agent_workflow({"tables": _DEMO_TABLES}, llm_config=cfg)

        self.assertIsNotNone(result["report"])
        self.assertEqual(result["report"]["status"],     "ok")
        self.assertEqual(result["report"]["rating"],     "A")
        self.assertEqual(result["report"]["company"],    "贵州茅台")
        self.assertEqual(result["report"]["stock_code"], "600519")

    def test_workflow_raises_on_all_invalid_records(self) -> None:
        bad_tables = [{"metric": "revenue", "period": "2024"}]   # 缺少 company
        with self.assertRaises(AgentWorkflowError):
            run_agent_workflow({"tables": bad_tables})


# ── Live 测试（需要真实 API Key + 网络）────────────────────────────────────────

def run_live_test(stock_code: str = "600519") -> None:
    """
    真实 LLM 调用测试。

    依赖：
      - 环境变量 LLM_API_KEY（或 OPENAI_API_KEY）
      - 可选：LLM_BASE_URL、LLM_MODEL
    """
    print("\n" + "=" * 60)
    print("  module_3_agent Live Test")
    print("=" * 60)

    # 1. 检测 LLM 配置
    try:
        cfg = LLMConfig.from_env()
        print(f"[OK] LLM 配置：model={cfg.model}, base_url={cfg.base_url}")
    except LLMConfigError as exc:
        print(f"[SKIP] {exc}")
        return

    # 2. 获取真实财务数据（可选，依赖 akshare）
    print(f"\n[1/3] 获取 {stock_code} 财务数据 …")
    try:
        import sys as _sys
        _sys.path.insert(0, str(_BACKEND))
        from module_1_data_api.finance_client import DataQuery, FinanceClient
        client = FinanceClient()
        result = client.fetch_all(DataQuery(stock_code=stock_code, start_year=2022, periods=4))
        tables = result["tables"]
        company = result.get("company", stock_code)
        print(f"  → 获取到 {len(tables)} 条记录，公司：{company}")
    except Exception as exc:
        print(f"  → akshare 获取失败（{exc}），使用内置 Demo 数据")
        tables  = _DEMO_TABLES
        company = "贵州茅台"

    # 3. Agent 工作流（含 LLM）
    print("\n[2/3] 运行 Agent 工作流 …")
    result = run_agent_workflow({"tables": tables}, llm_config=cfg)
    print(f"  → 对比结果：{len(result['comparisons'])} 条指标对比")

    # 4. 显示 LLM 报告
    print("\n[3/3] LLM 财务诊断报告")
    print("─" * 60)
    report = result.get("report")
    if report is None:
        print("  [SKIP] 未生成报告（comparisons 为空）")
        return

    if report["status"] == "failed":
        print(f"  [ERROR] {report['error']}")
        return

    print(f"公司：{report['company']}（{report['stock_code']}）")
    print(f"评级：{report['rating']}\n")
    print(f"【总体摘要】\n{report['summary']}\n")

    print("【核心亮点】")
    for i, h in enumerate(report["highlights"], 1):
        print(f"  {i}. {h}")

    print("\n【主要风险】")
    for i, r in enumerate(report["risks"], 1):
        print(f"  {i}. {r}")

    print("\n【投资建议】")
    for i, rec in enumerate(report["recommendations"], 1):
        print(f"  {i}. {rec}")

    print("\n" + "─" * 60)
    print("[DONE] Live test 完成。")


# ── 入口 ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    args = sys.argv[1:]
    live        = "--live"         in args
    prompt_only = "--prompt-only"  in args

    stock_code = "600519"
    for arg in args:
        if arg.startswith("--stock="):
            stock_code = arg.split("=", 1)[1].strip()
        elif arg == "--stock" and args.index(arg) + 1 < len(args):
            stock_code = args[args.index(arg) + 1].strip()

    if live:
        run_live_test(stock_code)
    elif prompt_only:
        print("── System Prompt ──")
        from module_3_agent.financial_agent import _SYSTEM_PROMPT
        print(_SYSTEM_PROMPT)
        print("\n── User Prompt (demo data) ──")
        print(FinancialAgent._build_user_prompt(_DEMO_COMPARISONS, "贵州茅台", "600519"))
    else:
        # 默认运行单元测试
        unittest.main(argv=[sys.argv[0]], verbosity=2)
