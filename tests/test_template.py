import unittest

from envgaps.template import parse_template


class ParseTemplateTests(unittest.TestCase):
    def test_reads_keys_values_and_lines(self):
        entries = parse_template("API_URL=http://localhost:3000\nDEBUG=true\n")
        self.assertEqual(
            [(e.name, e.value, e.line) for e in entries],
            [("API_URL", "http://localhost:3000", 1), ("DEBUG", "true", 2)],
        )

    def test_skips_blank_lines_and_comments(self):
        entries = parse_template("\ufeff# app\n\n  # indented comment\nTOKEN=abc # trailing\n")
        self.assertEqual([(e.name, e.value) for e in entries], [("TOKEN", "abc # trailing")])

    def test_accepts_export_and_quoted_values(self):
        entries = parse_template("export KEY=\"hello\"\nOTHER='x=y'\n")
        self.assertEqual([(e.name, e.value) for e in entries], [("KEY", "hello"), ("OTHER", "x=y")])

    def test_key_without_value_is_declared(self):
        entries = parse_template("EMPTY=\nBARE\nNOT A KEY=1\n")
        self.assertEqual([(e.name, e.value) for e in entries], [("EMPTY", ""), ("BARE", "")])

    def test_keeps_duplicates_in_order(self):
        entries = parse_template("A=1\nB=2\nA=3\n")
        self.assertEqual([(e.name, e.line) for e in entries], [("A", 1), ("B", 2), ("A", 3)])

    def test_handles_crlf(self):
        entries = parse_template("A=1\r\nB=2\r\n")
        self.assertEqual([(e.name, e.line) for e in entries], [("A", 1), ("B", 2)])


if __name__ == "__main__":
    unittest.main()
