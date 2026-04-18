import unittest

from api.pipeline_service import run_pipeline_demo, run_pipeline_live


def stub_spider_runner(**_kwargs):
    return {
        "source": "cninfo",
        "raw_count": 1,
        "pdf_urls": ["finalpage/empty.pdf"],
        "absolute_pdf_urls": ["http://static.cninfo.com.cn/finalpage/empty.pdf"],
        "status": "ok",
    }


class ApiPipelineTestCase(unittest.TestCase):
    def test_run_pipeline_demo_returns_trace(self) -> None:
        result = run_pipeline_demo(trace_id="trace-demo")
        self.assertEqual(result["trace_id"], "trace-demo")
        self.assertEqual(result["mode"], "demo")
        self.assertIn("agent", result)
        self.assertEqual(result["agent"]["status"], "partial_with_issues")
        self.assertTrue(len(result["parser"]["missing_values"]) > 0)

    def test_run_pipeline_live_failure_shape(self) -> None:
        result = run_pipeline_live(trace_id="trace-live", spider_runner=stub_spider_runner)
        self.assertEqual(result["trace_id"], "trace-live")
        self.assertEqual(result["mode"], "live")
        self.assertEqual(result["status"], "failed")
        self.assertIn("error", result)


if __name__ == "__main__":
    unittest.main()
