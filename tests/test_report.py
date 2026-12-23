import json
import unittest

from envgaps.report import build_report, format_github, format_json, format_text
from envgaps.scanner import Usage
from envgaps.template import Entry


def usage(name, file="app.py", line=1):
    return Usage(name=name, file=file, line=line, language="python")


class BuildReportTests(unittest.TestCase):
    def test_classifies_undocumented_unused_and_duplicates(self):
        usages = [
            usage("API_URL", line=3),
            usage("NEW_VAR", line=1),
            usage("NEW_VAR", "lib.py", 7),
        ]
        entries = [
            Entry("API_URL", "x", 1),
            Entry("OLD_VAR", "1", 2),
            Entry("DUP", "1", 3),
            Entry("DUP", "2", 5),
        ]
        report = build_report(usages, entries, ".env.example", 4)
        self.assertEqual([name for name, _ in report.undocumented], ["NEW_VAR"])
        self.assertEqual([u.file for u in report.undocumented[0][1]], ["app.py", "lib.py"])
        self.assertEqual(report.unused, ["DUP", "OLD_VAR"])
        self.assertEqual([dup.name for dup in report.duplicates], ["DUP"])
        self.assertTrue(report.duplicates[0].conflict)
        self.assertFalse(report.clean)

    def test_ignored_names_are_left_out(self):
        report = build_report(
            [usage("A"), usage("B")],
            [Entry("C", "", 1)],
            ".env.example",
            1,
            ignores=["A", "C"],
        )
        self.assertEqual([name for name, _ in report.undocumented], ["B"])
        self.assertEqual(report.unused, [])
        self.assertEqual(report.duplicates, [])

    def test_clean_report_messages(self):
        report = build_report([usage("A")], [Entry("A", "", 1)], ".env.example", 1)
        self.assertTrue(report.clean)
        self.assertIn("no drift", format_text(report))
        self.assertEqual(
            json.loads(format_json(report))["summary"],
            {"undocumented": 0, "unused": 0, "duplicates": 0},
        )
        self.assertIn("no drift", format_github(report))

    def test_text_json_and_github_render_findings(self):
        usages = [usage("NEW_VAR", "src/a.py", 4), usage("NEW_VAR", "src/b.py", 9)]
        entries = [Entry("OLD_VAR", "", 2), Entry("DUP", "1", 3), Entry("DUP", "1", 8)]
        report = build_report(usages, entries, ".env.example", 6)
        text = format_text(report)
        self.assertIn("Undocumented (1)", text)
        self.assertIn("    src/a.py:4", text)
        self.assertIn("Unused (2)", text)
        self.assertIn("Duplicates (1)", text)
        self.assertIn("DUP (lines 3, 8)", text)
        self.assertIn("envgaps sync", text)
        self.assertTrue(all(ord(ch) < 128 for ch in text))
        data = json.loads(format_json(report))
        self.assertEqual(data["summary"], {"undocumented": 1, "unused": 2, "duplicates": 1})
        self.assertEqual(
            data["undocumented"][0]["usages"],
            [{"file": "src/a.py", "line": 4}, {"file": "src/b.py", "line": 9}],
        )
        self.assertEqual(data["duplicates"], [{"name": "DUP", "lines": [3, 8], "conflict": False}])
        github = format_github(report)
        self.assertIn(
            "::error file=src/a.py,line=4,title=Undocumented env var::"
            "NEW_VAR is read in code (and 1 more) but missing from .env.example",
            github,
        )
        self.assertIn("::warning title=Unused env var::OLD_VAR", github)
        self.assertIn(
            "::warning title=Duplicate env var::DUP appears on lines 3, 8 of .env.example",
            github,
        )
        self.assertIn("envgaps: 1 undocumented, 2 unused, 1 duplicate", github)


if __name__ == "__main__":
    unittest.main()
