import json
import unittest
from pathlib import Path

from ai_ux_core.research_validation import build_traceability_map, validate_pipeline


ROOT = Path(__file__).parents[1]
FIXTURES = ROOT / "research_analysis" / "fixtures"


def load_fixture(name: str) -> dict:
    with (FIXTURES / name).open(encoding="utf-8") as handle:
        return json.load(handle)


class ResearchValidationTests(unittest.TestCase):
    def test_valid_pipeline_resolves_quotes_and_counts_unique_participants(self) -> None:
        payload = load_fixture("valid_pipeline.json")

        result = validate_pipeline(payload)

        self.assertTrue(result.passed, result.issues)
        self.assertEqual(result.theme_participant_counts["T1"], 3)
        self.assertEqual(
            result.resolved_highlights["H1"].quote,
            "后面的蔬菜经常冻住，后来我只能把它们移到中间层。",
        )

    def test_traceability_map_connects_report_to_original_turns(self) -> None:
        payload = load_fixture("valid_pipeline.json")
        result = validate_pipeline(payload)

        trace = build_traceability_map(payload, result)

        self.assertEqual(trace["I1"]["theme_id"], "T1")
        self.assertEqual({item["participant_id"] for item in trace["I1"]["evidence"]}, {"P01", "P02", "P03"})

    def test_invalid_pipeline_blocks_fabricated_quote_bad_count_and_report(self) -> None:
        result = validate_pipeline(load_fixture("invalid_pipeline.json"))
        codes = {issue.code for issue in result.issues}

        self.assertFalse(result.passed)
        self.assertIn("ANCHOR_NOT_FOUND", codes)
        self.assertIn("PARTICIPANT_COUNT_MISMATCH", codes)
        self.assertIn("OVERGENERALIZED_SINGLE_PARTICIPANT", codes)
        self.assertIn("REPORT_INSIGHT_NOT_APPROVED", codes)

    def test_all_prompt_schemas_are_valid_json(self) -> None:
        schema_dir = ROOT / "research_analysis" / "schemas"
        schemas = sorted(schema_dir.glob("*.schema.json"))

        self.assertEqual(len(schemas), 4)
        for path in schemas:
            with self.subTest(path=path.name):
                with path.open(encoding="utf-8") as handle:
                    schema = json.load(handle)
                self.assertEqual(schema["type"], "object")


if __name__ == "__main__":
    unittest.main()
