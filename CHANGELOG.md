# Changelog

## 0.1.0 - 2026-12-23

First release.

- `envgaps scan`: compares the env vars read in code with the env template
  (`.env.example`, `.env.sample`, `.env.template` or `.env.dist`) and reports
  undocumented, unused and duplicate variables.
- Reads Python, JavaScript/TypeScript (including `import.meta.env`, Deno and Bun),
  Go, Ruby and Rust, ignoring comments and Python docstrings.
- Output formats: `text`, `json` and `github` (workflow annotations).
- `--exclude`, `--ignore`, `--template` and `--fail-on undocumented|all|none`.
- `envgaps sync`: appends undocumented variables to the template as empty
  `KEY=` lines; `--dry-run` prints them without writing.
- Exit codes: 0 clean or below the threshold, 1 findings at or above it,
  2 bad arguments or layout.
- CI runs the 33 tests, a `pip install` smoke check and an example scan on
  Python 3.10 to 3.14.
- Zero dependencies, Python 3.10+.
