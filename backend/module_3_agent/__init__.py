"""
module_3_agent — 财务数据分析 Agent 层。

提供两层能力：
1. 确定性分析（无需 LLM）：数据校验 + 跨期指标对比，输出 comparisons 列表。
2. LLM 诊断报告（可选）：将 comparisons 喂给大模型，生成结构化中文财务报告。

快速使用（仅对比，不调用 LLM）：
    from module_3_agent import run_agent_workflow

    result = run_agent_workflow({"tables": finance_client_output["tables"]})
    # result["comparisons"] → 跨期指标对比列表

快速使用（含 LLM 报告）：
    from module_3_agent import run_agent_workflow
    from module_3_agent.financial_agent import LLMConfig

    result = run_agent_workflow(
        {"tables": finance_client_output["tables"]},
        llm_config=LLMConfig.from_env(),   # 读取 LLM_API_KEY 环境变量
    )
    # result["report"]["summary"] / result["report"]["rating"] / ...
"""

from .entry import AgentConfig, AgentWorkflowError, run_agent_workflow
from .financial_agent import (
    FinancialAgent,
    LLMCallError,
    LLMConfig,
    LLMConfigError,
)

__all__ = [
    # 确定性工作流
    "run_agent_workflow",
    "AgentConfig",
    "AgentWorkflowError",
    # LLM 层
    "FinancialAgent",
    "LLMConfig",
    "LLMConfigError",
    "LLMCallError",
]
