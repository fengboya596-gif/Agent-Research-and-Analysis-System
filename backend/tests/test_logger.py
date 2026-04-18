import io
import json
import logging
import unittest

from module_4_logger.logger import JsonFormatter, build_event_fields, get_logger, log_event


class LoggerModuleTestCase(unittest.TestCase):
    def test_logger_can_emit_json_message(self) -> None:
        logger = get_logger("test_logger_stream")
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.setFormatter(JsonFormatter())
        logger.handlers = [handler]

        fields = build_event_fields(
            stage="parser",
            cot="unit test trace",
            trace_id="trace-001",
            page=12,
            module_name="module_4_logger",
            source_file="demo.pdf",
        )
        log_event(logger, "info", "log_validation", **fields)

        output = stream.getvalue().strip()
        payload = json.loads(output)
        self.assertEqual(payload["event"], "log_validation")
        self.assertEqual(payload["trace_id"], "trace-001")
        self.assertEqual(payload["stage"], "parser")
        self.assertEqual(payload["page"], 12)
        self.assertEqual(payload["source_file"], "demo.pdf")

    def test_build_event_fields_generates_trace_id(self) -> None:
        fields = build_event_fields(stage="spider", cot="auto trace")
        self.assertIn("trace_id", fields)
        self.assertEqual(fields["stage"], "spider")
        self.assertEqual(fields["cot"], "auto trace")


if __name__ == "__main__":
    unittest.main()
