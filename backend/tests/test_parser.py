import unittest

from module_2_parser.entry import ParserDataError, run_parser_job


def extractor_with_missing_fields(_pdf_url: str):
    return [
        {
            "page": 8,
            "company": "Demo Co",
            "period": "2025Q4",
            "metric": "revenue",
            "value": "",
        }
    ]


def extractor_all_invalid(_pdf_url: str):
    return [
        {"company": "Bad Row Without Page", "value": "123"},
    ]


class ParserModuleTestCase(unittest.TestCase):
    def test_parser_entry_can_run_independently(self) -> None:
        result = run_parser_job({"pdf_urls": []})
        self.assertEqual(result["input_pdf_count"], 0)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["tables"], [])

    def test_parser_sets_null_without_hallucination(self) -> None:
        result = run_parser_job(
            {"pdf_urls": ["finalpage/demo.pdf"]},
            extractor=extractor_with_missing_fields,
        )
        self.assertEqual(result["status"], "partial_with_issues")
        self.assertEqual(result["tables"][0]["value"], None)
        self.assertEqual(result["tables"][0]["page"], 8)
        self.assertTrue(len(result["missing_values"]) > 0)

    def test_parser_raises_when_no_parseable_rows(self) -> None:
        with self.assertRaises(ParserDataError):
            run_parser_job(
                {"pdf_urls": ["finalpage/bad.pdf"]},
                extractor=extractor_all_invalid,
            )


if __name__ == "__main__":
    unittest.main()
