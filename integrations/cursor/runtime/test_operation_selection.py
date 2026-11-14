"""Selection follows docs/09 and the catalog it is given.

Build with only Research available is unavailable.
Explore with only Research available selects Research, including an explain-shaped intent.
When Explain is available, that same intent selects Explain.
"""

from __future__ import annotations

import unittest

import operation_selection as sel


def state(mode: str, intent: str) -> dict:
    return {
        "cycle_intent": intent,
        "execution_status": "active",
        "current_mode": mode,
        "scope": "feature X only",
        "open_questions": [],
        "authority_gates": [],
        "active_operation": None,
        "coherence_checklist": None,
    }


class SelectionCatalogTests(unittest.TestCase):
    def test_build_with_only_research_is_unavailable(self) -> None:
        out = sel.select(state("Build", "Implement feature X"), ["Research"])
        self.assertEqual(out["status"], "unavailable")
        self.assertIsNone(out["operation"])
        self.assertEqual(out["candidates"], [])

    def test_explain_intent_with_only_research_selects_research(self) -> None:
        intent = "Explain how Operation Selection fits into the Core architecture."
        out = sel.select(state("Explore", intent), ["Research"])
        self.assertEqual(out["status"], "selected")
        self.assertEqual(out["operation"], "Research")

    def test_explain_intent_selects_explain_when_both_are_available(self) -> None:
        intent = "Explain how Operation Selection fits into the Core architecture."
        out = sel.select(state("Explore", intent), ["Research", "Explain"])
        self.assertEqual(out["status"], "selected")
        self.assertEqual(out["operation"], "Explain")

    def test_analyze_intent_selects_analyze_only_when_available(self) -> None:
        intent = "Analyze constraints and risks for Operation Selection."
        only_research = sel.select(state("Model", intent), ["Research"])
        self.assertEqual(only_research["operation"], "Research")
        both = sel.select(state("Model", intent), ["Research", "Analyze"])
        self.assertEqual(both["operation"], "Analyze")


if __name__ == "__main__":
    unittest.main()
