"""Prøv fordeling med kopier av de fiktive kildene og rollene i en midlertidig mappe."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import frontier_sources as sources  # noqa: E402
import registry  # noqa: E402
from frontier_routes import routes  # noqa: E402


class FrontierRoutes(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        for folder in ("agents", ".agents/skills", ".claude/commands", "sops", "examples"):
            shutil.copytree(ROOT / folder, self.root / folder)
        shutil.copy(ROOT / "AGENTS.md", self.root)
        self.enterContext(patch.object(sources, "ROOT", self.root))

    def test_catalog_and_register(self):
        self.assertEqual(registry.check(self.root), [])
        catalog = routes([])
        self.assertFalse(catalog["steps"])
        plan = routes([topic["id"] for topic in catalog["topics"]])
        self.assertEqual([s["role"] for s in plan["steps"]], [row.slug for row in registry.load_register(self.root)])
        for step in plan["steps"]:
            self.assertTrue(step["reason"])
            mandate = (self.root / "agents" / step["role"] / "rolle.md").read_text()
            self.assertIn(step["reason"], mandate)
            self.assertIn(f'`{step["sop"]}`', mandate)
        self.assertFalse((self.root / "workspace").exists())

    def test_hints_preserve_prior_mandate_fingerprints(self):
        slugs = {row.slug for row in registry.load_register(self.root)}
        issues = []
        _, current = sources.team(slugs, issues)
        for slug in slugs:
            path = self.root / "agents" / slug / "rolle.md"
            original = "".join(line for line in path.read_text().splitlines(True) if not line.startswith("ruting:"))
            self.assertEqual(current[slug], sources.fingerprint(original))
        self.assertFalse(issues)

    def test_cost_only(self):
        plan = routes(["cost"])
        self.assertEqual(plan["decision"], "Rune")
        self.assertEqual([s["name"] for s in plan["steps"]],
                         ["Chief of Staff", "Financial Intelligence", "Quality Assurance"])
        self.assertEqual(plan["steps"][1]["sources"], ["F1"])

    def test_multiple_topics_separate_sources_and_shared_review(self):
        plan = routes(["cost", "tender"])
        self.assertEqual(plan, routes(["tender", "cost"]))
        first, tender, cost, qa = plan["steps"]
        self.assertEqual(tender["sources"], ["B1"])
        self.assertEqual(cost["sources"], ["F1"])
        self.assertEqual(qa["sources"], ["B1", "F1"])
        self.assertEqual(first["sources"], qa["sources"])
        self.assertEqual(qa["sop"], "sops/kontroll.md")

    def test_no_partial_or_free_text_assignment(self):
        for topics in (["cost", "hemmelig"], ["cost"] * 8, ["cost", "cost"], ["../"], "cost", [None]):
            with self.subTest(topics=topics):
                result = routes(topics)
                self.assertFalse(result["steps"])
                self.assertIn("Rune", result["reason"])
                self.assertNotIn("hemmelig", json.dumps(result))

    def test_unknown_cannot_be_claimed_by_a_role(self):
        path = self.root / "agents/lbs-financial-intelligence/rolle.md"
        path.write_text(path.read_text().replace('"cost"', '"unknown"'))
        for topics in (["unknown"], ["tender", "unknown"]):
            with self.subTest(topics=topics):
                result = routes(topics)
                self.assertFalse(result["steps"])
                self.assertIn("Rune", result["reason"])
                self.assertNotIn("unknown", [item["id"] for item in result["topics"]])

    def test_changed_case_source(self):
        path = self.root / "examples/M2-motereferat.md"
        path.write_text(path.read_text().replace("Y trenger X", "X trenger Y"))
        self.assertFalse(routes(["migration"])["steps"])
        self.assertTrue(routes(["cost"])["steps"])

    def test_missing_source(self):
        (self.root / "examples/F1-kostnadsark.md").unlink()
        self.assertFalse(routes(["cost"])["steps"])
        self.assertTrue(routes(["tender"])["steps"])

    def test_conflicting_or_unauthorized_hint(self):
        path = self.root / "agents/lbs-financial-intelligence/rolle.md"
        original = path.read_text()
        for old, new in [('"cost"', '"tender"'), ('"utforelse"', '"planlegging"')]:
            path.write_text(original.replace(old, new))
            self.assertFalse(routes(["tender", "cost"])["steps"])


if __name__ == "__main__":
    unittest.main()
