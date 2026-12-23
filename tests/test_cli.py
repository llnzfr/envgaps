import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from envgaps.cli import main


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / ".env.example").write_text(
            "# app\nAPI_URL=\nOLD_FLAG=1\n", encoding="utf-8"
        )
        (self.root / "app.py").write_text(
            "import os\nurl = os.getenv('API_URL')\nkey = os.getenv('SECRET_KEY')\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_scan_reports_drift_and_fails_by_default(self):
        code, out, err = run_cli("scan", str(self.root))
        self.assertEqual(code, 1)
        self.assertIn("Undocumented (1)", out)
        self.assertIn("SECRET_KEY", out)
        self.assertIn("app.py:3", out)
        self.assertIn("OLD_FLAG", out)
        self.assertEqual(err, "")

    def test_scan_json_and_fail_on_none(self):
        code, out, err = run_cli("scan", str(self.root), "--format", "json", "--fail-on", "none")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["template"], ".env.example")
        self.assertEqual(data["undocumented"][0]["name"], "SECRET_KEY")
        self.assertEqual(data["unused"], ["OLD_FLAG"])
        self.assertEqual(err, "")

    def test_fail_on_all_counts_unused(self):
        (self.root / "app.py").write_text("import os\nos.getenv('API_URL')\n", encoding="utf-8")
        code, out, _ = run_cli("scan", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("Unused (1)", out)
        code, _, _ = run_cli("scan", str(self.root), "--fail-on", "all")
        self.assertEqual(code, 1)

    def test_ignore_and_exclude(self):
        (self.root / "gen").mkdir()
        (self.root / "gen" / "x.js").write_text("process.env.GEN_VAR;\n", encoding="utf-8")
        code, out, _ = run_cli("scan", str(self.root), "--exclude", "gen", "--ignore", "SECRET_KEY")
        self.assertEqual(code, 0)
        self.assertNotIn("Undocumented", out)
        self.assertNotIn("GEN_VAR", out)
        self.assertIn("OLD_FLAG", out)

    def test_default_command_is_scan_for_path(self):
        code, out, _ = run_cli(str(self.root), "--fail-on", "none")
        self.assertEqual(code, 0)
        self.assertIn("SECRET_KEY", out)

    def test_missing_template_is_an_error(self):
        empty = self.root / "empty"
        empty.mkdir()
        code, out, err = run_cli("scan", str(empty))
        self.assertEqual(code, 2)
        self.assertIn("no env template found", err)
        self.assertEqual(out, "")

    def test_custom_template_and_missing_path(self):
        (self.root / "env.sample").write_text("API_URL=\nOLD_FLAG=1\n", encoding="utf-8")
        code, out, _ = run_cli(
            "scan",
            str(self.root),
            "--template",
            str(self.root / "env.sample"),
            "--fail-on",
            "none",
        )
        self.assertEqual(code, 0)
        self.assertIn("env.sample", out)
        code, _, err = run_cli("scan", str(self.root / "nope"))
        self.assertEqual(code, 2)
        self.assertIn("not a directory", err)

    def test_template_flag_rejects_missing_file(self):
        code, _, err = run_cli("scan", str(self.root), "--template", "missing.env")
        self.assertEqual(code, 2)
        self.assertIn("template not found", err)

    def test_sync_adds_missing_keys_once(self):
        code, out, _ = run_cli("sync", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("SECRET_KEY", out)
        content = (self.root / ".env.example").read_text(encoding="utf-8")
        self.assertTrue(content.startswith("# app\nAPI_URL=\nOLD_FLAG=1\n"))
        self.assertIn("# Added by envgaps\nSECRET_KEY=\n", content)
        code, out, _ = run_cli("sync", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("nothing to add", out)
        self.assertEqual(content, (self.root / ".env.example").read_text(encoding="utf-8"))

    def test_sync_dry_run_does_not_write(self):
        before = (self.root / ".env.example").read_bytes()
        code, out, _ = run_cli("sync", str(self.root), "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("would add 1 variable", out)
        self.assertIn("SECRET_KEY", out)
        self.assertEqual(before, (self.root / ".env.example").read_bytes())

    def test_sync_keeps_crlf_line_endings(self):
        (self.root / ".env.example").write_bytes(b"API_URL=\r\nOLD_FLAG=1")
        code, _, _ = run_cli("sync", str(self.root))
        self.assertEqual(code, 0)
        raw = (self.root / ".env.example").read_bytes()
        self.assertTrue(raw.startswith(b"API_URL=\r\nOLD_FLAG=1\r\n\r\n# Added by envgaps\r\n"))
        self.assertTrue(raw.endswith(b"SECRET_KEY=\r\n"))

    def test_sync_creates_block_in_empty_template(self):
        (self.root / ".env.example").write_text("", encoding="utf-8")
        (self.root / "app.py").write_text("import os\nos.getenv('ONLY_VAR')\n", encoding="utf-8")
        code, _, _ = run_cli("sync", str(self.root))
        self.assertEqual(code, 0)
        self.assertEqual(
            (self.root / ".env.example").read_text(encoding="utf-8"),
            "# Added by envgaps\nONLY_VAR=\n",
        )

    def test_version(self):
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit) as caught:
            main(["--version"])
        self.assertEqual(caught.exception.code, 0)
        self.assertRegex(out.getvalue(), r"^envgaps \d+\.\d+\.\d+")


if __name__ == "__main__":
    unittest.main()
