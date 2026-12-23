import tempfile
import unittest
from pathlib import Path

from envgaps.patterns import scan_text
from envgaps.scanner import scan_project


class PatternTests(unittest.TestCase):
    def test_python_reads(self):
        source = (
            "import os\n"
            "a = os.getenv('A')\n"
            "b = os.environ['B']\n"
            'c = os.environ.get("C")\n'
            "d = os.environ.setdefault('D', '1')\n"
            "e = os.environ.pop('E', None)\n"
            "from os import environ, getenv\n"
            "f = environ['F']\n"
            'g = getenv("G")\n'
        )
        self.assertEqual(
            scan_text(source, "python"),
            [("A", 2), ("B", 3), ("C", 4), ("D", 5), ("E", 6), ("F", 8), ("G", 9)],
        )

    def test_python_comments_and_docstrings_are_ignored(self):
        source = (
            '"""Example: os.getenv("DOC_VAR")"""\n'
            "# old = os.getenv('OLD')\n"
            "value = os.environ['REAL']  # os.getenv('TAIL')\n"
        )
        self.assertEqual(scan_text(source, "python"), [("REAL", 3)])

    def test_javascript_reads(self):
        source = (
            "const a = process.env.API_URL;\n"
            'const b = process.env["SECRET_KEY"];\n'
            "const c = import.meta.env.VITE_FLAG;\n"
            "const d = Deno.env.get('DENO_VAR');\n"
            "const e = Bun.env.BUN_VAR;\n"
        )
        self.assertEqual(
            scan_text(source, "javascript"),
            [
                ("API_URL", 1),
                ("SECRET_KEY", 2),
                ("VITE_FLAG", 3),
                ("DENO_VAR", 4),
                ("BUN_VAR", 5),
            ],
        )

    def test_javascript_comments_are_ignored(self):
        source = (
            "// process.env.OLD one\n"
            "/* process.env.OLD_TWO\n"
            "   process.env.OLD_THREE */\n"
            "const url = process.env['KEEP'] + ' // not a comment';\n"
        )
        self.assertEqual(scan_text(source, "javascript"), [("KEEP", 4)])

    def test_go_reads(self):
        source = 'package main\nfunc main() { os.Getenv("GO_VAR"); os.LookupEnv("GO_TWO") }\n'
        self.assertEqual(scan_text(source, "go"), [("GO_TWO", 2), ("GO_VAR", 2)])

    def test_ruby_reads(self):
        source = "x = ENV['RUBY_VAR']\ny = ENV.fetch('RUBY_TWO')\nz = ENV[\"RUBY_THREE\"]\n"
        self.assertEqual(
            scan_text(source, "ruby"),
            [("RUBY_VAR", 1), ("RUBY_TWO", 2), ("RUBY_THREE", 3)],
        )

    def test_rust_reads(self):
        source = (
            'let a = std::env::var("RUST_VAR");\n'
            'let b = env::var_os("RUST_TWO");\n'
            'let c = option_env!("RUST_THREE");\n'
        )
        self.assertEqual(
            scan_text(source, "rust"),
            [("RUST_VAR", 1), ("RUST_TWO", 2), ("RUST_THREE", 3)],
        )

    def test_unknown_language_finds_nothing(self):
        self.assertEqual(scan_text("os.getenv('X')\n", "cobol"), [])


class ProjectScanTests(unittest.TestCase):
    def test_walks_source_files_and_skips_noise(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("import os\nos.getenv('APP_VAR')\n", encoding="utf-8")
            (root / "web").mkdir()
            (root / "web" / "main.ts").write_text(
                "export const k = process.env.WEB_VAR;\n", encoding="utf-8"
            )
            (root / "node_modules").mkdir()
            (root / "node_modules" / "dep.js").write_text(
                "process.env.DEP_VAR;\n", encoding="utf-8"
            )
            (root / "dist").mkdir()
            (root / "dist" / "bundle.js").write_text(
                "process.env.OUT_VAR;\n", encoding="utf-8"
            )
            (root / "lib.min.js").write_text("process.env.MIN_VAR;\n", encoding="utf-8")
            (root / ".hidden").mkdir()
            (root / ".hidden" / "x.py").write_text("os.getenv('HIDDEN')\n", encoding="utf-8")
            (root / "blob.js").write_bytes(b"\x00\x01process.env.BIN_VAR;\n")
            usages, files = scan_project(root)
            self.assertEqual(files, 3)
            self.assertEqual(
                [(u.name, u.file, u.line) for u in usages],
                [("APP_VAR", "app.py", 2), ("WEB_VAR", "web/main.ts", 1)],
            )

    def test_exclude_and_ignore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "keep.py").write_text("os.getenv('KEEP')\nos.getenv('SKIP')\n", encoding="utf-8")
            (root / "gen").mkdir()
            (root / "gen" / "a.py").write_text("os.getenv('GEN_VAR')\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_a.py").write_text("os.getenv('TEST_VAR')\n", encoding="utf-8")
            usages, files = scan_project(root, excludes=["gen", "tests/*"], ignores=["SKIP"])
            self.assertEqual(files, 1)
            self.assertEqual([u.name for u in usages], ["KEEP"])


if __name__ == "__main__":
    unittest.main()
