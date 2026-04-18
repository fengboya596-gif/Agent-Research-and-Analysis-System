"""
module_1_spider 独立测试脚本。

运行方式
--------
# 仅单元测试（不访问网络，不需要 Playwright 浏览器）
python -m module_1_spider.test_spider

# 真实访问巨潮（需联网 + playwright install chromium）
python -m module_1_spider.test_spider --live

# 有头浏览器（可视化调试，配合 --live 使用）
python -m module_1_spider.test_spider --live --headful

# 通过 pytest 运行（仅单元测试部分）
pytest backend/module_1_spider/test_spider.py -v
"""

import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

# 确保以独立脚本运行时也能找到包
_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
_BACKEND = _ROOT / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from module_1_spider.juchao_spider import (
    REPORT_CATEGORY,
    STOCK_META,
    AnnouncementInfo,
    DownloadResult,
    JuchaoSpider,
    SpiderQuery,
)


# ── 辅助：不启动浏览器的裸 Spider 实例 ────────────────────────────────────────

def _bare_spider(tmp_dir: str | Path | None = None) -> JuchaoSpider:
    """创建不启动浏览器的 JuchaoSpider 实例，仅用于纯逻辑测试。"""
    spider = JuchaoSpider.__new__(JuchaoSpider)
    spider.download_dir  = Path(tmp_dir) if tmp_dir else Path(tempfile.mkdtemp())
    spider.headless      = True
    spider.timeout_ms    = 30_000
    spider.slow_mo       = 0
    spider.warm_up       = True
    spider._playwright   = None
    spider._context      = None
    spider._page         = None
    return spider


# ── 单元测试 ──────────────────────────────────────────────────────────────────

class TestSpiderQuery(unittest.TestCase):
    """SpiderQuery 参数推导测试。"""

    def test_date_auto_filled_from_year(self) -> None:
        q = SpiderQuery(stock_code="600519", year=2024)
        self.assertEqual(q.date_from, "2024-01-01")
        self.assertEqual(q.date_to,   "2025-06-30")

    def test_date_manual_override(self) -> None:
        q = SpiderQuery(stock_code="600519", year=2024,
                        date_from="2024-03-01", date_to="2024-12-31")
        self.assertEqual(q.date_from, "2024-03-01")
        self.assertEqual(q.date_to,   "2024-12-31")

    def test_report_type_default(self) -> None:
        q = SpiderQuery(stock_code="000001", year=2023)
        self.assertEqual(q.report_type, "annual")


class TestStockMeta(unittest.TestCase):
    """STOCK_META 数据完整性校验。"""

    def test_maotai_entry(self) -> None:
        name, exchange = STOCK_META["600519"]
        self.assertEqual(name,     "贵州茅台")
        self.assertEqual(exchange, "sse")

    def test_ping_an_bank_entry(self) -> None:
        name, exchange = STOCK_META["000001"]
        self.assertEqual(name,     "平安银行")
        self.assertEqual(exchange, "szse")

    def test_all_exchanges_valid(self) -> None:
        valid = {"sse", "szse"}
        for code, (_, exch) in STOCK_META.items():
            self.assertIn(exch, valid, f"非法交易所标识 for {code}: {exch}")


class TestBuildPayload(unittest.TestCase):
    """_build_payload 参数构造测试。"""

    def test_known_stock_sse(self) -> None:
        spider  = _bare_spider()
        payload = spider._build_payload(SpiderQuery(stock_code="600519", year=2024))
        self.assertEqual(payload["stock"],   "600519,贵州茅台")
        self.assertEqual(payload["column"],  "sse")
        self.assertEqual(payload["category"], "category_ndbg_sse")
        self.assertIn("2024-01-01", payload["seDate"])
        self.assertIn("2025-06-30", payload["seDate"])

    def test_known_stock_szse(self) -> None:
        spider  = _bare_spider()
        payload = spider._build_payload(SpiderQuery(stock_code="000001", year=2023))
        self.assertEqual(payload["column"],   "szse")
        self.assertEqual(payload["category"], "category_ndbg_szsh")

    def test_unknown_sh_prefix_fallback(self) -> None:
        spider  = _bare_spider()
        payload = spider._build_payload(SpiderQuery(stock_code="688001", year=2024))
        self.assertEqual(payload["stock"],  "688001")
        self.assertEqual(payload["column"], "sse")

    def test_unknown_sz_prefix_fallback(self) -> None:
        spider  = _bare_spider()
        payload = spider._build_payload(SpiderQuery(stock_code="001234", year=2024))
        self.assertEqual(payload["column"], "szse")

    def test_semi_annual_category(self) -> None:
        spider  = _bare_spider()
        payload = spider._build_payload(
            SpiderQuery(stock_code="600519", year=2024, report_type="semi-annual")
        )
        self.assertEqual(payload["category"], "category_bndbg_sse")

    def test_tabname_always_fulltext(self) -> None:
        spider  = _bare_spider()
        payload = spider._build_payload(SpiderQuery(stock_code="600519", year=2024))
        self.assertEqual(payload["tabName"], "fulltext")


class TestParseAnnouncements(unittest.TestCase):
    """_parse_announcements 解析测试。"""

    SAMPLE_RAW: dict[str, Any] = {
        "announcements": [
            {
                "secCode": "600519",
                "secName": "贵州茅台",
                "announcementTitle": "贵州茅台2024年年度报告",
                "announcementTime":  "2025-03-28",
                "adjunctUrl":        "finalpage/2025-03-28/xxxxxxxx.PDF",
            },
            {
                # 无附件 URL，应被过滤掉
                "secCode": "600519",
                "secName": "贵州茅台",
                "announcementTitle": "无 PDF 公告",
                "announcementTime":  "2025-04-01",
                "adjunctUrl":        "",
            },
        ]
    }

    def test_filters_empty_adjunct_url(self) -> None:
        result = JuchaoSpider._parse_announcements(self.SAMPLE_RAW)
        self.assertEqual(len(result), 1)

    def test_announcement_fields_populated(self) -> None:
        result = JuchaoSpider._parse_announcements(self.SAMPLE_RAW)
        ann    = result[0]
        self.assertEqual(ann.stock_code, "600519")
        self.assertEqual(ann.company,    "贵州茅台")
        self.assertIn("2024", ann.title)
        self.assertEqual(ann.date, "2025-03-28")

    def test_absolute_pdf_url_prefix(self) -> None:
        result = JuchaoSpider._parse_announcements(self.SAMPLE_RAW)
        self.assertTrue(result[0].absolute_pdf_url.startswith("http://static.cninfo.com.cn/"))

    def test_empty_announcements_key(self) -> None:
        result = JuchaoSpider._parse_announcements({})
        self.assertEqual(result, [])

    def test_none_announcements_value(self) -> None:
        result = JuchaoSpider._parse_announcements({"announcements": None})
        self.assertEqual(result, [])


class TestSafeFilename(unittest.TestCase):
    """_safe_filename 安全性测试。"""

    def _ann(self, title: str = "2024年年度报告") -> AnnouncementInfo:
        return AnnouncementInfo(
            stock_code="600519",
            company="贵州茅台",
            title=title,
            date="2025-03-28",
            pdf_url="finalpage/2025-03-28/xxx.PDF",
            absolute_pdf_url="",
        )

    def test_always_ends_with_pdf(self) -> None:
        self.assertTrue(JuchaoSpider._safe_filename(self._ann()).endswith(".pdf"))

    def test_no_path_separators(self) -> None:
        filename = JuchaoSpider._safe_filename(self._ann())
        self.assertNotIn("/",  filename)
        self.assertNotIn("\\", filename)
        self.assertNotIn(":",  filename)

    def test_length_capped_at_124(self) -> None:
        ann      = self._ann(title="A" * 300)
        filename = JuchaoSpider._safe_filename(ann)
        self.assertLessEqual(len(filename), 125)  # 120 chars + ".pdf"

    def test_stock_code_in_filename(self) -> None:
        filename = JuchaoSpider._safe_filename(self._ann())
        self.assertIn("600519", filename)


class TestDownloadPdf(unittest.TestCase):
    """download_pdf 本地缓存与错误处理测试。"""

    def _ann(self) -> AnnouncementInfo:
        return AnnouncementInfo(
            stock_code="600519",
            company="贵州茅台",
            title="2024年年度报告",
            date="2025-03-28",
            pdf_url="finalpage/2025-03-28/xxx.PDF",
            absolute_pdf_url="http://static.cninfo.com.cn/finalpage/2025-03-28/xxx.PDF",
        )

    def test_skips_download_if_file_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            spider   = _bare_spider(tmp)
            ann      = self._ann()
            filename = JuchaoSpider._safe_filename(ann)
            (Path(tmp) / filename).write_bytes(b"%PDF-1.7 cached")

            result = spider.download_pdf(ann)
            self.assertTrue(result.success)
            self.assertTrue(result.local_path.endswith(filename))

    def test_returns_failure_on_fetch_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            spider = _bare_spider(tmp)
            # _context 为 None，_fetch_pdf_bytes 会抛 RuntimeError
            ann    = self._ann()
            result = spider.download_pdf(ann)
            self.assertFalse(result.success)
            self.assertNotEqual(result.error, "")

    def test_writes_bytes_to_disk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            spider = _bare_spider(tmp)
            ann    = self._ann()
            # Mock _fetch_pdf_bytes，不启动浏览器
            spider._fetch_pdf_bytes = lambda _url: b"%PDF-1.7 fake"  # type: ignore[method-assign]
            spider._context         = MagicMock()  # 防止 RuntimeError 卫语句

            result = spider.download_pdf(ann)
            self.assertTrue(result.success)
            content = Path(result.local_path).read_bytes()
            self.assertEqual(content, b"%PDF-1.7 fake")


class TestSearchAndDownload(unittest.TestCase):
    """search_and_download 集成逻辑测试（Mock 网络）。"""

    _FAKE_RAW: dict[str, Any] = {
        "announcements": [
            {
                "secCode": "600519",
                "secName": "贵州茅台",
                "announcementTitle": f"贵州茅台2024年年度报告_第{i}份",
                "announcementTime":  "2025-03-28",
                "adjunctUrl":        f"finalpage/2025-03-28/{i:04d}.PDF",
            }
            for i in range(1, 8)
        ]
    }

    def test_max_count_limits_downloads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            spider = _bare_spider(tmp)
            spider._post_api          = lambda _p: self._FAKE_RAW       # type: ignore[method-assign]
            spider._fetch_pdf_bytes   = lambda _u: b"%PDF-1.7 x"        # type: ignore[method-assign]
            spider._context           = MagicMock()

            results = spider.search_and_download(
                SpiderQuery(stock_code="600519", year=2024), max_count=3
            )
            self.assertEqual(len(results), 3)

    def test_all_succeed_with_mock_network(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            spider = _bare_spider(tmp)
            spider._post_api        = lambda _p: self._FAKE_RAW          # type: ignore[method-assign]
            spider._fetch_pdf_bytes = lambda _u: b"%PDF-1.7 x"           # type: ignore[method-assign]
            spider._context         = MagicMock()

            results = spider.search_and_download(
                SpiderQuery(stock_code="600519", year=2024), max_count=5
            )
            self.assertTrue(all(r.success for r in results))


# ── 真实网络集成测试 ────────────────────────────────────────────────────────────

def run_live_test(headless: bool = True) -> None:
    """
    真实访问巨潮，搜索贵州茅台 2024 年报并下载第一份。

    前置条件：
        pip install playwright
        playwright install chromium
        （并确保网络可访问 cninfo.com.cn）
    """
    download_dir = Path(__file__).parent / "downloads"
    print(f"\n[live] 下载目录：{download_dir.resolve()}")

    query = SpiderQuery(
        stock_code="600519",
        year=2024,
        report_type="annual",
        page_size=5,
    )

    print(f"[live] 查询参数：股票={query.stock_code}，年份={query.year}，"
          f"日期={query.date_from}~{query.date_to}")

    with JuchaoSpider(
        download_dir=download_dir,
        headless=headless,
        timeout_ms=45_000,
    ) as spider:
        print("[live] 正在访问巨潮首页暖机...")
        print("[live] 正在查询公告列表...")
        announcements = spider.search(query)
        print(f"[live] 找到 {len(announcements)} 条公告")

        if not announcements:
            print("[live] 未找到公告，请检查网络连接或调整搜索参数")
            return

        print("[live] 公告列表（前 5 条）：")
        for i, ann in enumerate(announcements[:5], 1):
            print(f"  {i}. [{ann.date}] {ann.company} - {ann.title}")

        first = announcements[0]
        print(f"\n[live] 开始下载：{first.title}")
        result = spider.download_pdf(first)

        if result.success:
            print(f"[live] ✓ 下载成功：{result.local_path}")
            size = Path(result.local_path).stat().st_size
            print(f"[live]   文件大小：{size:,} 字节")
        else:
            print(f"[live] ✗ 下载失败：{result.error}")


# ── 入口 ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    live_mode = "--live"    in sys.argv
    headful   = "--headful" in sys.argv

    if live_mode:
        run_live_test(headless=not headful)
    else:
        # 过滤掉自定义参数，防止 unittest.main 解析报错
        filtered_argv = [a for a in sys.argv if a not in ("--live", "--headful")]
        unittest.main(argv=filtered_argv, verbosity=2)
