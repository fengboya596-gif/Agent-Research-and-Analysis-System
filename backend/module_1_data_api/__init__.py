"""
module_1_data_api — A 股上市公司财务数据 API 层。

基于 akshare 直接获取结构化财务数据，替代原有爬取 PDF 方案。

依赖安装：
    pip install akshare pandas

快速使用：

    from module_1_data_api import FinanceClient, DataQuery

    result = FinanceClient().fetch_all(DataQuery(stock_code="600519"))
    # result["tables"] 直接传入 module_3_agent.run_agent_workflow()
"""

from .finance_client import (
    DataQuery,
    FinanceClient,
    FinanceDataError,
    STOCK_NAME_MAP,
)

__all__ = [
    "FinanceClient",
    "DataQuery",
    "FinanceDataError",
    "STOCK_NAME_MAP",
]
