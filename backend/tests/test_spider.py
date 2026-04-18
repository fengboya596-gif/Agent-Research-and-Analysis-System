import unittest

from module_1_spider.entry import (
    SpiderConfig,
    SpiderRequestError,
    download_pdf,
    run_spider_job,
)


class FakeResponse:
    def __init__(self, payload=None, status_code=200, content=b"%PDF-1.7 mock"):
        self._payload = payload
        self.status_code = status_code
        self.content = content

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"status={self.status_code}")

    def json(self):
        return self._payload


class FakeClientSuccess:
    def post(self, _url, data=None):
        return FakeResponse(
            {
                "announcements": [
                    {"adjunctUrl": "finalpage/2026-04-16/123.PDF"},
                    {"adjunctUrl": "finalpage/2026-04-16/456.PDF"},
                ],
                "echo": data or {},
            }
        )

    def get(self, _url):
        return FakeResponse(content=b"%PDF-1.7 demo")


class FakeClientFail:
    def post(self, _url, data=None):
        return FakeResponse({}, status_code=500)

    def get(self, _url):
        return FakeResponse({}, status_code=500)


class SpiderModuleTestCase(unittest.TestCase):
    def test_spider_entry_can_run_independently(self) -> None:
        result = run_spider_job(
            SpiderConfig(max_retries=2),
            client=FakeClientSuccess(),
            query_payload={"pageNum": 1, "pageSize": 30},
        )
        self.assertEqual(result["source"], "cninfo")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["pdf_urls"]), 2)
        self.assertEqual(len(result["absolute_pdf_urls"]), 2)

    def test_spider_retries_and_raises(self) -> None:
        with self.assertRaises(SpiderRequestError):
            run_spider_job(SpiderConfig(max_retries=2), client=FakeClientFail())

    def test_pdf_download(self) -> None:
        content = download_pdf(
            "finalpage/2026-04-16/123.PDF",
            SpiderConfig(max_retries=2),
            client=FakeClientSuccess(),
        )
        self.assertTrue(content.startswith(b"%PDF"))

    def test_pdf_download_retries_and_raises(self) -> None:
        with self.assertRaises(SpiderRequestError):
            download_pdf(
                "finalpage/2026-04-16/123.PDF",
                SpiderConfig(max_retries=2),
                client=FakeClientFail(),
            )


if __name__ == "__main__":
    unittest.main()
