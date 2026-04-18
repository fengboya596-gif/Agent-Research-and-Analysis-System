"""
巨潮资讯网 Playwright 爬虫核心模块。

依赖安装：
    pip install playwright
    playwright install chromium

基本用法：
    from module_1_spider.juchao_spider import JuchaoSpider, SpiderQuery

    query = SpiderQuery(stock_code="600519", year=2024, report_type="annual")

    with JuchaoSpider(download_dir="module_1_spider/downloads") as spider:
        results = spider.search_and_download(query, max_count=3)
        for r in results:
            if r.success:
                print(r.local_path, r.announcement.title)

设计要点：
  - 先访问首页暖机，让浏览器建立真实 session / cookies，规避简单风控。
  - 用 Playwright APIRequestContext（携带浏览器 cookies）POST 巨潮查询接口，
    替代裸 httpx 请求，抗 anti-bot 能力更强。
  - PDF 通过同一 browser context 的 request.get() 下载，保证 Referer 正确。
  - 支持 headless / headful 两种模式；headful 便于手动调试或验证码处理。
"""

import time
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# pip install playwright && playwright install chromium
from playwright.sync_api import BrowserContext, Page, Playwright, sync_playwright

# ── 常量 ──────────────────────────────────────────────────────────────────────

BASE_URL         = "https://www.cninfo.com.cn"
ANNOUNCEMENT_API = "/new/hisAnnouncement/query"
STATIC_PREFIX    = "http://static.cninfo.com.cn/"
HOME_URL         = f"{BASE_URL}/new/index"

# 股票代码 → (公司名, 交易所列标识)
STOCK_META: dict[str, tuple[str, str]] = {
    "000001": ("平安银行", "szse"),
    "000002": ("万科A",   "szse"),
    "000858": ("五粮液",  "szse"),
    "002415": ("海康威视","szse"),
    "002594": ("比亚迪",  "szse"),
    "300015": ("爱尔眼科","szse"),
    "300059": ("东方财富","szse"),
    "300750": ("宁德时代","szse"),
    "600000": ("浦发银行","sse"),
    "600009": ("上海机场","sse"),
    "600016": ("民生银行","sse"),
    "600019": ("宝钢股份","sse"),
    "600028": ("中国石化","sse"),
    "600030": ("中信证券","sse"),
    "600036": ("招商银行","sse"),
    "600050": ("中国联通","sse"),
    "600276": ("恒瑞医药","sse"),
    "600309": ("万华化学","sse"),
    "600519": ("贵州茅台","sse"),
    "600690": ("海尔智家","sse"),
    "600887": ("伊利股份","sse"),
    "600900": ("长江电力","sse"),
    "601012": ("隆基绿能","sse"),
    "601088": ("中国神华","sse"),
    "601166": ("兴业银行","sse"),
    "601288": ("农业银行","sse"),
    "601318": ("中国平安","sse"),
    "601398": ("工商银行","sse"),
    "601601": ("中国太保","sse"),
    "601628": ("中国人寿","sse"),
    "601857": ("中国石油","sse"),
    "601888": ("中国中免","sse"),
    "603259": ("药明康德","sse"),
    "688599": ("天合光能","sse"),
}

# 报告类型 → 各交易所对应的 category 参数
REPORT_CATEGORY: dict[str, dict[str, str]] = {
    "annual":      {"szse": "category_ndbg_szsh", "sse": "category_ndbg_sse"},
    "semi-annual": {"szse": "category_bndbg_szsh", "sse": "category_bndbg_sse"},
    "quarterly":   {"szse": "category_yjdbg_szsh", "sse": "category_yjdbg_sse"},
}


# ── 数据类 ────────────────────────────────────────────────────────────────────

@dataclass
class SpiderQuery:
    """爬虫搜索参数。"""
    stock_code:  str             # 股票代码，如 "600519"
    year:        int             # 财报年份，如 2024
    report_type: str = "annual"  # annual / semi-annual / quarterly
    page_num:    int = 1
    page_size:   int = 30
    date_from:   str = ""        # 留空则由 year 自动推导
    date_to:     str = ""

    def __post_init__(self) -> None:
        if not self.date_from:
            self.date_from = f"{self.year}-01-01"
        if not self.date_to:
            # 年报通常在次年 4~5 月发布，搜索窗口延至次年 6 月底
            self.date_to = f"{self.year + 1}-06-30"


@dataclass
class AnnouncementInfo:
    """单条公告元数据。"""
    stock_code:       str
    company:          str
    title:            str
    date:             str   # "YYYY-MM-DD"
    pdf_url:          str   # 相对路径
    absolute_pdf_url: str   # 完整 URL


@dataclass
class DownloadResult:
    """单份 PDF 下载结果。"""
    announcement: AnnouncementInfo
    local_path:   str    # 本地绝对路径（成功时非空）
    success:      bool
    error:        str = ""


# ── 核心爬虫类 ────────────────────────────────────────────────────────────────

class JuchaoSpider:
    """
    巨潮资讯网 Playwright 爬虫。

    推荐以 context-manager 方式使用，确保浏览器资源正确释放：

        with JuchaoSpider(download_dir="module_1_spider/downloads") as spider:
            results = spider.search_and_download(
                SpiderQuery(stock_code="600519", year=2024)
            )
    """

    def __init__(
        self,
        download_dir: str | Path = "downloads",
        headless: bool = True,
        timeout_ms: int = 30_000,
        slow_mo: int = 0,
        warm_up: bool = True,
    ) -> None:
        """
        Args:
            download_dir: PDF 保存目录，不存在时自动创建。
            headless:     True=无头模式（生产）；False=有头模式（调试）。
            timeout_ms:   单次网络请求超时（毫秒）。
            slow_mo:      每步操作额外延迟（毫秒），调试时可设 500~1000。
            warm_up:      是否先访问首页建立 session，默认开启。
        """
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.headless   = headless
        self.timeout_ms = timeout_ms
        self.slow_mo    = slow_mo
        self.warm_up    = warm_up

        self._playwright: Playwright | None    = None
        self._context:    BrowserContext | None = None
        self._page:       Page | None           = None

    # ── context-manager ───────────────────────────────────────────────────

    def __enter__(self) -> "JuchaoSpider":
        self._start()
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def _start(self) -> None:
        self._playwright = sync_playwright().start()
        browser = self._playwright.chromium.launch(
            headless=self.headless,
            slow_mo=self.slow_mo,
        )
        self._context = browser.new_context(
            accept_downloads=True,
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
            locale="zh-CN",
            extra_http_headers={"Accept-Language": "zh-CN,zh;q=0.9"},
        )
        self._page = self._context.new_page()
        if self.warm_up:
            self._warm_up()

    def _warm_up(self) -> None:
        """
        访问首页 + 公告搜索页，让浏览器完整执行 JS、写入所有 cookies/session。

        必须访问公告搜索页（而不只是首页），因为巨潮 API 校验的 session 由
        搜索页的 JS 初始化，仅访问首页不足以通过服务端验证。
        """
        search_page = f"{BASE_URL}/new/commonUrl/pageOfSearch?url=disclosure/list/search&lastPage=index"
        for url in [HOME_URL, search_page]:
            try:
                self._page.goto(url, timeout=self.timeout_ms, wait_until="networkidle")
                time.sleep(1.5)
            except Exception:
                # 超时不中断流程；关键在于 cookies 已部分写入
                pass

    def close(self) -> None:
        """释放浏览器资源。"""
        try:
            if self._context:
                self._context.close()
        finally:
            if self._playwright:
                self._playwright.stop()
        self._context   = None
        self._page      = None
        self._playwright = None

    # ── 公开接口 ──────────────────────────────────────────────────────────

    def search(self, query: SpiderQuery) -> list[AnnouncementInfo]:
        """
        查询巨潮公告列表。

        Returns:
            AnnouncementInfo 列表；若无匹配则返回空列表。
        """
        payload = self._build_payload(query)
        raw     = self._post_api(payload)
        return self._parse_announcements(raw)

    def download_pdf(self, ann: AnnouncementInfo) -> DownloadResult:
        """
        下载单个公告 PDF 到 download_dir。

        若文件已存在则直接返回本地路径，不重复下载。
        """
        filename   = self._safe_filename(ann)
        local_path = self.download_dir / filename

        if local_path.exists():
            return DownloadResult(announcement=ann, local_path=str(local_path), success=True)

        try:
            pdf_bytes = self._fetch_pdf_bytes(ann.absolute_pdf_url)
            local_path.write_bytes(pdf_bytes)
            return DownloadResult(announcement=ann, local_path=str(local_path), success=True)
        except Exception as exc:
            return DownloadResult(announcement=ann, local_path="", success=False, error=str(exc))

    def search_and_download(
        self,
        query: SpiderQuery,
        max_count: int = 5,
    ) -> list[DownloadResult]:
        """
        搜索并批量下载 PDF，最多下载 max_count 份。

        Returns:
            DownloadResult 列表（含成功/失败信息）。
        """
        announcements = self.search(query)
        return [self.download_pdf(ann) for ann in announcements[:max_count]]

    # ── 内部方法 ──────────────────────────────────────────────────────────

    def _build_payload(self, query: SpiderQuery) -> dict[str, Any]:
        """将 SpiderQuery 转换为巨潮 POST 表单参数。"""
        code             = query.stock_code.strip()
        name, exchange   = STOCK_META.get(code, ("", ""))

        # 未知股票：按代码前缀推导交易所
        if not exchange:
            exchange = "sse" if code.startswith("6") else "szse"

        cat_map  = REPORT_CATEGORY.get(query.report_type, REPORT_CATEGORY["annual"])
        category = cat_map.get(exchange, cat_map["szse"])

        return {
            "stock":    f"{code},{name}" if name else code,
            "tabName":  "fulltext",
            "column":   exchange,
            "pageNum":  query.page_num,
            "pageSize": query.page_size,
            "category": category,
            "seDate":   f"{query.date_from}~{query.date_to}",
        }

    def _post_api(self, payload: dict[str, Any]) -> dict[str, Any]:
        """
        在页面内部用 JavaScript fetch() 发 POST 请求。

        通过 page.evaluate() 让请求从真实页面上下文中发出，自动携带
        当前页面的所有 cookies，与用户手动点击搜索行为完全一致，
        无法被反爬机制识别为自动化请求。
        """
        if self._page is None:
            raise RuntimeError("Spider 未启动，请通过 context-manager 使用。")

        url  = f"{BASE_URL}{ANNOUNCEMENT_API}"
        # 手动 URL 编码，确保中文/特殊字符正确传输
        body = "&".join(
            f"{urllib.parse.quote(str(k))}={urllib.parse.quote(str(v))}"
            for k, v in payload.items()
        )

        result: dict[str, Any] = self._page.evaluate(
            """async ([url, body, timeoutMs]) => {
                const ctrl = new AbortController();
                const tid   = setTimeout(() => ctrl.abort(), timeoutMs);
                try {
                    const resp = await fetch(url, {
                        method:      'POST',
                        credentials: 'include',
                        headers: {
                            'Content-Type':     'application/x-www-form-urlencoded; charset=UTF-8',
                            'X-Requested-With': 'XMLHttpRequest',
                        },
                        body:   body,
                        signal: ctrl.signal,
                    });
                    if (!resp.ok) throw new Error('HTTP_' + resp.status);
                    return await resp.json();
                } finally {
                    clearTimeout(tid);
                }
            }""",
            [url, body, self.timeout_ms],
        )
        return result

    def _fetch_pdf_bytes(self, pdf_url: str) -> bytes:
        """
        在页面内部用 fetch() 下载 PDF，携带真实 Referer 和 cookies。

        返回值经 base64 中转，避免二进制数据在 JS↔Python 边界丢失。
        """
        if self._page is None:
            raise RuntimeError("Spider 未启动，请通过 context-manager 使用。")

        b64: str = self._page.evaluate(
            """async ([url, referer, timeoutMs]) => {
                const ctrl = new AbortController();
                const tid   = setTimeout(() => ctrl.abort(), timeoutMs);
                try {
                    const resp = await fetch(url, {
                        credentials: 'include',
                        headers: { 'Referer': referer },
                        signal: ctrl.signal,
                    });
                    if (!resp.ok) throw new Error('HTTP_' + resp.status);
                    const buf   = await resp.arrayBuffer();
                    const bytes = new Uint8Array(buf);
                    let binary  = '';
                    for (const b of bytes) binary += String.fromCharCode(b);
                    return btoa(binary);
                } finally {
                    clearTimeout(tid);
                }
            }""",
            [pdf_url, BASE_URL, self.timeout_ms],
        )
        import base64
        return base64.b64decode(b64)

    @staticmethod
    def _parse_announcements(raw: dict[str, Any]) -> list[AnnouncementInfo]:
        """从巨潮 JSON 响应中解析公告列表，过滤无附件条目。"""
        items: list[dict[str, Any]] = raw.get("announcements") or []
        result: list[AnnouncementInfo] = []
        for item in items:
            adj_url = item.get("adjunctUrl", "").strip()
            if not adj_url:
                continue
            result.append(AnnouncementInfo(
                stock_code=item.get("secCode", ""),
                company=item.get("secName", ""),
                title=item.get("announcementTitle", ""),
                date=item.get("announcementTime", "")[:10],
                pdf_url=adj_url,
                absolute_pdf_url=f"{STATIC_PREFIX}{adj_url.lstrip('/')}",
            ))
        return result

    @staticmethod
    def _safe_filename(ann: AnnouncementInfo) -> str:
        """
        将公告信息转换为安全的本地文件名（最长 120 字符 + .pdf）。
        """
        raw  = f"{ann.stock_code}_{ann.date}_{ann.title}"
        safe = "".join(c if (c.isalnum() or c in "-_.") else "_" for c in raw)
        return safe[:120] + ".pdf"
