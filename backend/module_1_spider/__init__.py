"""
module_1_spider — 巨潮资讯网财报爬虫模块。

包含两种驱动：
  - entry.py         httpx 直连驱动（轻量，适合已有 session/代理的场景）
  - juchao_spider.py Playwright 浏览器驱动（抗风控，推荐用于生产）

快速使用 Playwright 驱动：

    from module_1_spider.juchao_spider import JuchaoSpider, SpiderQuery

    with JuchaoSpider(download_dir="module_1_spider/downloads") as spider:
        results = spider.search_and_download(
            SpiderQuery(stock_code="600519", year=2024)
        )
"""

from .juchao_spider import (
    AnnouncementInfo,
    DownloadResult,
    JuchaoSpider,
    SpiderQuery,
)

__all__ = [
    "JuchaoSpider",
    "SpiderQuery",
    "AnnouncementInfo",
    "DownloadResult",
]
