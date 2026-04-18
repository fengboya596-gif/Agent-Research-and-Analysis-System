"""
财务分析 Agent — 核心 LLM 调用层。

将 run_agent_workflow() 产出的结构化对比数据喂给 LLM，生成中文财务诊断报告。

环境变量：
    LLM_API_KEY   （必须）API Key，支持 OpenAI / DeepSeek / Qwen / 任何兼容接口
    LLM_BASE_URL  （可选）API 根地址，默认 https://api.openai.com/v1
    LLM_MODEL     （可选）模型名称，默认 gpt-4o-mini

快速使用：
    from module_3_agent.financial_agent import FinancialAgent

    agent  = FinancialAgent()          # 自动读取环境变量
    report = agent.generate_report(
        comparisons=workflow_result["comparisons"],
        company="贵州茅台",
        stock_code="600519",
    )
    # report["summary"] / report["highlights"] / report["risks"] / ...
"""

import json
import os
import re
from dataclasses import dataclass
from typing import Any

import httpx

from module_4_logger.logger import get_logger, log_event

logger = get_logger("module_3_agent.financial_agent")

_DEFAULT_BASE_URL  = "https://api.openai.com/v1"
_DEFAULT_MODEL     = "gpt-4o-mini"
_DEFAULT_TIMEOUT   = 60.0
_DEFAULT_MAX_TOKENS = 2048
_DEFAULT_TEMPERATURE = 0.3   # 财务分析偏保守，低温度减少幻觉


# ── 配置 ──────────────────────────────────────────────────────────────────────

@dataclass
class LLMConfig:
    """LLM 调用配置，支持所有 OpenAI 兼容 API。"""
    api_key:     str
    model:       str   = _DEFAULT_MODEL
    base_url:    str   = _DEFAULT_BASE_URL
    timeout:     float = _DEFAULT_TIMEOUT
    max_tokens:  int   = _DEFAULT_MAX_TOKENS
    temperature: float = _DEFAULT_TEMPERATURE

    @classmethod
    def from_env(cls) -> "LLMConfig":
        """从环境变量读取配置，未设置 API Key 时抛出 LLMConfigError。"""
        api_key = os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            raise LLMConfigError(
                "未找到 LLM API Key。请设置环境变量 LLM_API_KEY 或 OPENAI_API_KEY。"
            )
        return cls(
            api_key=api_key,
            model=os.environ.get("LLM_MODEL", _DEFAULT_MODEL),
            base_url=os.environ.get("LLM_BASE_URL", _DEFAULT_BASE_URL).rstrip("/"),
        )


# ── 异常 ──────────────────────────────────────────────────────────────────────

class LLMConfigError(RuntimeError):
    """API Key 缺失或配置无效。"""


class LLMCallError(RuntimeError):
    """LLM API 调用失败（网络/鉴权/格式异常）。"""


# ── 核心 Agent ────────────────────────────────────────────────────────────────

class FinancialAgent:
    """
    财务诊断 Agent。

    输入：run_agent_workflow()["comparisons"] 的结构化对比数据。
    输出：包含摘要、亮点、风险、建议、评级的诊断报告字典。

    兼容任何 OpenAI Chat Completions 格式 API：
      - OpenAI (gpt-4o, gpt-4o-mini …)
      - DeepSeek (deepseek-chat, deepseek-reasoner …)
      - 阿里云百炼 (qwen-plus, qwen-max …)
      - 月之暗面 Moonshot (moonshot-v1-8k …)
      - 本地 Ollama（设置 base_url=http://localhost:11434/v1）
    """

    def __init__(self, config: LLMConfig | None = None) -> None:
        self._config = config or LLMConfig.from_env()

    # ── 公开接口 ──────────────────────────────────────────────────────────────

    def generate_report(
        self,
        comparisons: list[dict[str, Any]],
        company: str = "",
        stock_code: str = "",
    ) -> dict[str, Any]:
        """
        调用 LLM 生成财务诊断报告。

        Parameters
        ----------
        comparisons  : run_agent_workflow()["comparisons"] 的输出列表
        company      : 公司中文名称（用于报告标题）
        stock_code   : 6 位股票代码

        Returns
        -------
        {
            "company":         "贵州茅台",
            "stock_code":      "600519",
            "summary":         "总体摘要...",
            "highlights":      ["核心亮点1", ...],
            "risks":           ["主要风险1", ...],
            "recommendations": ["投资建议1", ...],
            "rating":          "A",     # A/B/C/D
            "raw_llm_output":  "...",   # LLM 原始输出，便于调试
            "status":          "ok" | "failed",
            "error":           None | "错误信息",
        }
        """
        log_event(
            logger, "info", "financial_agent_started",
            module_name="module_3_agent",
            cot=(
                f"generating LLM report for company={company or 'unknown'}, "
                f"model={self._config.model}, comparisons={len(comparisons)}"
            ),
        )

        if not comparisons:
            return self._empty_report(company, stock_code, error="无对比数据，无法生成报告")

        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user",   "content": self._build_user_prompt(comparisons, company, stock_code)},
        ]

        try:
            raw_text = self._call_llm(messages)
        except LLMCallError as exc:
            log_event(
                logger, "error", "financial_agent_llm_failed",
                module_name="module_3_agent", error=str(exc),
                cot="LLM API call failed, returning empty report",
            )
            return self._empty_report(company, stock_code, error=str(exc))

        parsed = _parse_llm_response(raw_text)
        parsed.update({
            "company":        company,
            "stock_code":     stock_code,
            "raw_llm_output": raw_text,
            "status":         "ok",
            "error":          None,
        })

        log_event(
            logger, "info", "financial_agent_done",
            module_name="module_3_agent",
            cot=f"report generated, rating={parsed.get('rating', '?')}",
        )
        return parsed

    # ── 内部：Prompt 构建 ─────────────────────────────────────────────────────

    @staticmethod
    def _build_user_prompt(
        comparisons: list[dict[str, Any]],
        company: str,
        stock_code: str,
    ) -> str:
        lines: list[str] = []

        header = f"公司：{company}（{stock_code}）" if company else "公司：未知"
        lines.append(header)
        lines.append("")

        # 报告期范围
        periods: set[str] = set()
        for c in comparisons:
            if c.get("baseline_period"):
                periods.add(c["baseline_period"])
            if c.get("target_period"):
                periods.add(c["target_period"])
        if periods:
            sorted_periods = sorted(periods)
            lines.append(f"对比区间：{sorted_periods[0]}  →  {sorted_periods[-1]}")
            lines.append("")

        lines.append("财务指标对比明细：")
        lines.append("─" * 64)

        for c in comparisons:
            metric        = c.get("metric", "未知指标")
            baseline_val  = c.get("baseline_value")
            target_val    = c.get("target_value")
            delta         = c.get("delta")
            change_ratio  = c.get("change_ratio")
            baseline_p    = c.get("baseline_period", "?")
            target_p      = c.get("target_period",   "?")

            if target_val is None:
                lines.append(
                    f"• {metric}：仅有单期数据（{baseline_p}: {_fmt(baseline_val)}），无法对比"
                )
                continue

            # 变化率字符串
            ratio_str = ""
            if change_ratio is not None:
                sign      = "+" if change_ratio >= 0 else ""
                ratio_str = f"（{sign}{change_ratio * 100:.2f}%）"

            delta_sign = "+" if (delta or 0) >= 0 else ""
            lines.append(
                f"• {metric}\n"
                f"    {baseline_p}：{_fmt(baseline_val)}\n"
                f"    {target_p}：{_fmt(target_val)}\n"
                f"    变化：{delta_sign}{_fmt(delta)}{ratio_str}"
            )

        lines.append("─" * 64)
        lines.append("\n请严格按 JSON 格式输出财务诊断报告。")
        return "\n".join(lines)

    # ── 内部：LLM 调用 ────────────────────────────────────────────────────────

    def _call_llm(self, messages: list[dict[str, str]]) -> str:
        """调用 OpenAI Chat Completions 兼容接口，返回模型回复文本。"""
        url = f"{self._config.base_url}/chat/completions"
        payload = {
            "model":       self._config.model,
            "messages":    messages,
            "max_tokens":  self._config.max_tokens,
            "temperature": self._config.temperature,
            "response_format": {"type": "json_object"},   # 强制 JSON 模式（支持的模型）
        }
        headers = {
            "Authorization": f"Bearer {self._config.api_key}",
            "Content-Type":  "application/json",
        }

        try:
            with httpx.Client(timeout=self._config.timeout) as client:
                resp = client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise LLMCallError(
                f"HTTP {exc.response.status_code}: {exc.response.text[:300]}"
            ) from exc
        except httpx.RequestError as exc:
            raise LLMCallError(f"网络请求失败: {exc}") from exc
        except Exception as exc:  # noqa: BLE001
            raise LLMCallError(f"LLM 调用异常: {exc}") from exc

        data = resp.json()
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise LLMCallError(f"LLM 响应格式异常: {json.dumps(data)[:300]}") from exc

    # ── 静态工具 ──────────────────────────────────────────────────────────────

    @staticmethod
    def _empty_report(company: str, stock_code: str, error: str = "") -> dict[str, Any]:
        return {
            "company":         company,
            "stock_code":      stock_code,
            "summary":         "",
            "highlights":      [],
            "risks":           [],
            "recommendations": [],
            "rating":          "N/A",
            "raw_llm_output":  "",
            "status":          "failed",
            "error":           error,
        }


# ── System Prompt ─────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """\
你是一位资深 A 股财务分析师，擅长解读上市公司财务报告和跨期指标对比。
用户将提供一家公司最近两期财务指标的变化数据（含绝对值和变化量）。

请从专业角度撰写一份简洁、客观、有深度的财务诊断报告，重点关注：
1. 盈利能力趋势（净利润、净资产收益率、每股收益）
2. 营收成长性（营业收入增速）
3. 偿债与财务健康（负债率、现金流）
4. 潜在风险与不确定性
5. 对投资者的实际指导意义

严格按照以下 JSON 格式输出，不要输出 JSON 以外的任何内容：
{
  "summary":         "2-4 句话，总体评价公司财务状况和本期变化趋势",
  "highlights":      ["核心亮点，每条≤40字", "..."],
  "risks":           ["主要风险，每条≤40字", "..."],
  "recommendations": ["面向投资者的建议，每条≤40字", "..."],
  "rating":          "综合评级：A（优秀）/ B（良好）/ C（一般）/ D（较差）"
}
"""


# ── 辅助函数 ──────────────────────────────────────────────────────────────────

def _fmt(v: float | None) -> str:
    """将财务数值格式化为易读的中文字符串。"""
    if v is None:
        return "N/A"
    abs_v = abs(v)
    if abs_v >= 1e8:
        return f"{v / 1e8:.2f} 亿"
    if abs_v >= 1e4:
        return f"{v / 1e4:.2f} 万"
    return f"{v:.4f}"


def _parse_llm_response(raw: str) -> dict[str, Any]:
    """
    从 LLM 输出中提取结构化报告字典。

    容错策略：
      1. 直接 json.loads
      2. 去掉 Markdown 代码块后 json.loads
      3. 正则提取第一个 {...} 块后 json.loads
      4. 全部失败则返回空模板
    """
    text = raw.strip()

    # 去掉 ```json ... ``` 或 ``` ... ``` 包装
    if text.startswith("```"):
        inner_lines = text.split("\n")
        text = "\n".join(
            inner_lines[1:-1] if inner_lines[-1].strip() == "```" else inner_lines[1:]
        ).strip()

    def _try_parse(s: str) -> dict[str, Any] | None:
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            return None

    data = _try_parse(text)

    if data is None:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            data = _try_parse(match.group())

    if not isinstance(data, dict):
        data = {}

    return {
        "summary":         data.get("summary",         ""),
        "highlights":      data.get("highlights",      []),
        "risks":           data.get("risks",           []),
        "recommendations": data.get("recommendations", []),
        "rating":          data.get("rating",          "N/A"),
    }
