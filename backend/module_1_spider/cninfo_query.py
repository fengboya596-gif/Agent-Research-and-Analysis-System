"""
巨潮资讯网公告查询辅助模块。
负责将用户输入的股票代码/日期/类别拼装成巨潮接口所需参数。
"""

from dataclasses import dataclass
from typing import Any


# 巨潮 stock 字段要求格式：股票代码,公司简称
# 这里提供常见股票的名称映射，未知代码会降级只传代码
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
    "688599": "天合光能",
}

CNINFO_CATEGORY_MAP: dict[str, dict[str, str]] = {
    "category_ndbg_szsh":  {"column": "szse", "label": "年度报告（深交所）"},
    "category_ndbg_sse":   {"column": "sse",  "label": "年度报告（上交所）"},
    "category_bndbg_szsh": {"column": "szse", "label": "半年报（深交所）"},
    "category_bndbg_sse":  {"column": "sse",  "label": "半年报（上交所）"},
    "category_yjdbg_szsh": {"column": "szse", "label": "季报（深交所）"},
    "category_yjdbg_sse":  {"column": "sse",  "label": "季报（上交所）"},
}


@dataclass
class SearchQuery:
    stocks: list[str]              # 股票代码列表，如 ["000001", "600036"]
    date_from: str                 # "2024-01-01"
    date_to: str                   # "2025-12-31"
    category: str = "category_ndbg_szsh"
    page_size: int = 30
    page_num: int = 1


def _build_stock_str(codes: list[str]) -> str:
    """
    巨潮 stock 字段格式：多个股票用 '+' 分隔，每个条目是 "代码,公司名"。
    未知代码降级只传代码（巨潮会尝试匹配）。
    """
    parts: list[str] = []
    for code in codes:
        code = code.strip()
        if not code:
            continue
        name = STOCK_NAME_MAP.get(code, "")
        parts.append(f"{code},{name}" if name else code)
    return "+".join(parts)


def build_cninfo_payload(query: SearchQuery) -> dict[str, Any]:
    """把 SearchQuery 转成巨潮接口的 POST body。"""
    cat    = CNINFO_CATEGORY_MAP.get(query.category, {})
    column = cat.get("column", "szse")

    return {
        "stock":    _build_stock_str(query.stocks),
        "tabName":  "fulltext",        # 巨潮固定值，不能用 category 名
        "column":   column,
        "pageNum":  query.page_num,
        "pageSize": query.page_size,
        "category": query.category,    # 报告类别过滤
        "seDate":   f"{query.date_from}~{query.date_to}",
    }


def parse_announcement_list(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """从巨潮返回 JSON 中提取公告列表（带 pdf_url / title / date / stock）。"""
    announcements = payload.get("announcements") or []
    results: list[dict[str, Any]] = []
    for item in announcements:
        adj_url = item.get("adjunctUrl") or ""
        if not adj_url:
            continue
        results.append({
            "stock_code":       item.get("secCode", ""),
            "company":          item.get("secName", ""),
            "title":            item.get("announcementTitle", ""),
            "date":             item.get("announcementTime", ""),
            "pdf_url":          adj_url,
            "absolute_pdf_url": f"http://static.cninfo.com.cn/{adj_url.lstrip('/')}",
        })
    return results
