import unittest

from module_3_agent.entry import AgentWorkflowError, run_agent_workflow


class AgentModuleTestCase(unittest.TestCase):
    def test_agent_entry_can_run_independently(self) -> None:
        result = run_agent_workflow({"tables": []})
        self.assertIn("validation", result["tasks"])
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["comparisons"], [])

    def test_agent_comparison_pipeline(self) -> None:
        parser_payload = {
            "tables": [
                {"company": "A", "metric": "revenue", "period": "2024Q4", "value": 100.0},
                {"company": "A", "metric": "revenue", "period": "2025Q4", "value": 130.0},
            ]
        }
        result = run_agent_workflow(parser_payload)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["valid_records"], 2)
        self.assertEqual(len(result["comparisons"]), 1)
        self.assertEqual(result["comparisons"][0]["delta"], 30.0)

    def test_agent_strict_null_policy(self) -> None:
        parser_payload = {
            "tables": [
                {"company": "A", "metric": "revenue", "period": "2025Q4", "value": None},
            ]
        }
        with self.assertRaises(AgentWorkflowError):
            run_agent_workflow(parser_payload)


if __name__ == "__main__":
    unittest.main()
