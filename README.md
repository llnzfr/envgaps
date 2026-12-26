<p align="center">
  <img src="assets/banner.svg" alt="envgaps banner" width="100%">
</p>

<h1 align="center">envgaps</h1>

<p align="center">
  <a href="https://github.com/llnzfr/envgaps/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/llnzfr/envgaps/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776ab?logo=python&logoColor=white">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green">
  <img alt="Dependencies: none" src="https://img.shields.io/badge/dependencies-none-brightgreen">
  <a href="https://github.com/llnzfr/envgaps/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/llnzfr/envgaps?style=flat&logo=github"></a>
  <a href="https://7owy.fun"><img alt="Support on 7owy.fun" src="https://img.shields.io/badge/%E2%98%95_support-7owy.fun-ff6f91"></a>
</p>

Find the environment variables your code reads that `.env.example` does not list,
and the ones `.env.example` lists that nothing reads.

An env template drifts in two directions, and both hurt:

- A variable is added to the code but not to `.env.example`. It works on the
  machine of whoever added it and fails on a fresh clone or in production.
- A key stays in `.env.example` after the code that read it is gone. New team
  members set values nobody uses and wonder what breaks if they remove them.

`envgaps` compares the two sides and tells you where they disagree, in the
terminal, in JSON or as GitHub Actions annotations.

## Install

No dependencies; Python 3.10 or newer.

```sh
pipx install git+https://github.com/llnzfr/envgaps
# or
pip install git+https://github.com/llnzfr/envgaps
```

Run it from a checkout without installing:

```sh
PYTHONPATH=src python -m envgaps scan path/to/project
```

## Quick start

```sh
cd your-project
envgaps scan
```

The example in [`example/`](example) produces:

```text
envgaps: .env.example vs 3 files

Undocumented (3): read in code, missing from .env.example
  SMTP_URL
    app.py:7
  STRIPE_SECRET_KEY
    billing/stripe.py:7
  VITE_ANALYTICS_URL
    web/analytics.ts:2

Unused (2): in .env.example, not read in the scanned code
  FEATURE_NEW_BILLING
  LEGACY_EXPORT

Duplicates (1): repeated in .env.example
  PORT (lines 3, 6)

3 undocumented, 2 unused, 1 duplicate
Add the missing keys to the template with: envgaps sync
```

`scan` exits with code 1 when there are undocumented variables, so it works as
a CI gate out of the box. Fix the undocumented ones by hand, or append them as
empty `KEY=` lines:

```sh
envgaps sync            # edits .env.example
envgaps sync --dry-run  # prints what it would add
```

`sync` is idempotent: a second run finds nothing to add.

## What gets scanned

Source files with these extensions are read; comments and Python docstrings are
ignored, so commented-out code does not count.

| Language | Extensions | Matches |
| --- | --- | --- |
| Python | `.py`, `.pyi` | `os.environ["X"]`, `os.environ.get("X")`, `os.environ.setdefault`, `os.environ.pop`, `os.getenv("X")`, and the same through `from os import environ, getenv` |
| JavaScript / TypeScript | `.js`, `.jsx`, `.mjs`, `.cjs`, `.ts`, `.tsx`, `.mts`, `.cts`, `.vue`, `.svelte` | `process.env.X`, `process.env["X"]`, `import.meta.env.X`, `Bun.env.X`, `Deno.env.get("X")` |
| Go | `.go` | `os.Getenv("X")`, `os.LookupEnv("X")` |
| Ruby | `.rb` | `ENV["X"]`, `ENV.fetch("X")` |
| Rust | `.rs` | `env::var("X")`, `std::env::var_os("X")`, `option_env!("X")` |

Skipped by default: hidden folders, `node_modules`, `vendor`, `venv`, `.venv`,
`dist`, `build`, `target`, coverage and tool caches, `*.min.js`, binary files and
files over 1 MB.

The template is the first of `.env.example`, `.env.sample`, `.env.template` or
`.env.dist` in the project root, unless you pass `--template FILE`. It accepts
`KEY=value`, `KEY=`, `export KEY=value`, quoted values and comments; a key that
appears more than once is reported as a duplicate (and flagged when the values
differ).

Limits worth knowing: matching is text-based, so a variable name computed at
runtime (`os.getenv(prefix + "_URL")`) is not seen and counts as unused in the
template. Only the template is checked; a key documented only in the README is
still reported as undocumented.

## Commands

### `envgaps scan [PATH]`

`PATH` defaults to `.`. It is also the default command: `envgaps ./project`
means `envgaps scan ./project`.

| Option | Meaning |
| --- | --- |
| `--template FILE` | Template to compare with. Relative paths are from the current directory. |
| `--format text\|json\|github` | Output format. Default `text`. |
| `--exclude GLOB` | Skip paths that match; repeatable. With a slash it matches the relative path; without one it matches any file or folder name. |
| `--ignore VARS` | Comma-separated variable names to leave out of the report; repeatable. |
| `--fail-on undocumented\|all\|none` | When to exit 1. Default `undocumented`. |

Exit codes: `0` clean or below the threshold, `1` findings at or above the
threshold, `2` bad arguments or layout (missing template, path is not a folder).

### `envgaps sync [PATH]`

Appends the variables the code reads and the template lacks, as empty `KEY=`
lines under a `# Added by envgaps` comment. Accepts `--template`, `--exclude`,
`--ignore` and `--dry-run`.

## In CI

A workflow step with the `github` format turns findings into annotations on the
pull request:

```yaml
- uses: actions/setup-python@v5
  with:
    python-version: "3.12"
- run: pip install git+https://github.com/llnzfr/envgaps
- run: envgaps scan --format github
```

The JSON format is there for scripts:

```json
{
  "template": ".env.example",
  "scanned_files": 3,
  "summary": { "undocumented": 3, "unused": 2, "duplicates": 1 },
  "undocumented": [
    { "name": "SMTP_URL", "usages": [{ "file": "app.py", "line": 7 }] }
  ],
  "unused": ["FEATURE_NEW_BILLING", "LEGACY_EXPORT"],
  "duplicates": [{ "name": "PORT", "lines": [3, 6], "conflict": false }]
}
```

With [pre-commit](https://pre-commit.com):

```yaml
repos:
  - repo: https://github.com/llnzfr/envgaps
    rev: v0.1.0
    hooks:
      - id: envgaps
```

## Development

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m envgaps scan example --fail-on none
```

The code is in `src/envgaps`: `patterns.py` (language patterns and comment
stripping), `scanner.py` (project walk), `template.py` (template parser),
`report.py` (findings and output formats) and `cli.py` (arguments and exit
codes). Tests use only the standard library and build throwaway projects in
temporary folders.

## License

MIT

## Support this project

If this tool saves you time, you can support its development with crypto:

| Coin | Address |
| --- | --- |
| Bitcoin (BTC) | `bc1qnj5js9852vjmumhcdaha4mnhc7xts35s72cgwj` |
| Ethereum (ETH and EVM chains) | `0x4d294f2d6Aa0561c57BaBF7Bb232F51cC478Ccbe` |
| Solana (SOL) | `2td52UovFixDkG745QpEkVZaACpBnH1EdDWKej9oihLy` |

More about me at [7owy.fun](https://7owy.fun) · GitHub [@llnzfr](https://github.com/llnzfr).
