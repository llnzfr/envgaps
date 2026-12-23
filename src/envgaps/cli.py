"""Command line interface: envgaps scan and envgaps sync."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from . import __version__
from .report import Report, build_report, format_github, format_json, format_text
from .scanner import scan_project
from .template import TEMPLATE_NAMES, find_template, parse_template

SUBCOMMANDS = ("scan", "sync")
HELP_FLAGS = ("-h", "--help", "--version")


class CliError(Exception):
    """A problem with the arguments or the project layout; exit code 2."""


def _split_values(values: Sequence[str]) -> List[str]:
    names: List[str] = []
    for value in values:
        for part in value.split(","):
            part = part.strip()
            if part:
                names.append(part)
    return names


def _resolve_template(args: argparse.Namespace, root: Path) -> Tuple[Path, str]:
    """Return the template path and its display name, or raise CliError."""
    if args.template:
        path = Path(args.template).expanduser()
        if not path.is_absolute():
            path = Path.cwd() / path
        if not path.is_file():
            raise CliError(f"template not found: {args.template}")
    else:
        found = find_template(root)
        if found is None:
            names = ", ".join(TEMPLATE_NAMES)
            raise CliError(
                f"no env template found in {args.path} (looked for {names}); pass --template PATH"
            )
        path = found
    try:
        display = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        display = str(path)
    return path, display


def _project_root(args: argparse.Namespace) -> Path:
    root = Path(args.path).expanduser().resolve()
    if not root.is_dir():
        raise CliError(f"{args.path} is not a directory")
    return root


def _build(args: argparse.Namespace) -> Report:
    root = _project_root(args)
    template_path, display = _resolve_template(args, root)
    entries = parse_template(template_path.read_text(encoding="utf-8", errors="replace"))
    ignores = _split_values(args.ignore)
    usages, files = scan_project(root, excludes=args.exclude, ignores=ignores)
    return build_report(
        usages, entries, template=display, scanned_files=files, ignores=ignores
    )


def _cmd_scan(args: argparse.Namespace) -> int:
    report = _build(args)
    if args.format == "json":
        output = format_json(report)
    elif args.format == "github":
        output = format_github(report)
    else:
        output = format_text(report)
    print(output)
    if args.fail_on == "none":
        return 0
    if args.fail_on == "all":
        return 0 if report.clean else 1
    return 1 if report.undocumented else 0


def _cmd_sync(args: argparse.Namespace) -> int:
    root = _project_root(args)
    template_path, display = _resolve_template(args, root)
    raw = template_path.read_bytes().decode("utf-8", errors="replace")
    entries = parse_template(raw)
    ignores = _split_values(args.ignore)
    usages, _files = scan_project(root, excludes=args.exclude, ignores=ignores)
    documented = {entry.name for entry in entries}
    missing = sorted({usage.name for usage in usages if usage.name not in documented})
    if not missing:
        print(f"envgaps: nothing to add, every variable read in code is already in {display}")
        return 0
    count = len(missing)
    noun = "variable" if count == 1 else "variables"
    if args.dry_run:
        print(f"envgaps: would add {count} {noun} to {display}:")
        for name in missing:
            print(f"  {name}")
        return 0
    newline = "\r\n" if "\r\n" in raw else "\n"
    addition = ""
    if raw and not raw.endswith("\n"):
        addition += newline
    if raw.strip():
        addition += newline
    addition += f"# Added by envgaps{newline}" + "".join(f"{name}={newline}" for name in missing)
    template_path.write_bytes((raw + addition).encode("utf-8"))
    print(f"envgaps: added {count} {noun} to {display}:")
    for name in missing:
        print(f"  {name}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="envgaps",
        description=(
            "Find env vars your code reads that the env template (.env.example) lacks, "
            "and template entries that nothing reads."
        ),
    )
    parser.add_argument("--version", action="version", version=f"envgaps {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser(
        "scan",
        help="report undocumented, unused and duplicate variables",
        description=(
            "Scan the code for env reads and compare them with the env template. "
            "This is the default command when none is given."
        ),
    )
    scan.add_argument("path", nargs="?", default=".", help="project directory to scan (default: .)")
    scan.add_argument(
        "--template",
        metavar="FILE",
        help=(
            "env template to compare with (default: first of "
            + ", ".join(TEMPLATE_NAMES)
            + " in the project root)"
        ),
    )
    scan.add_argument(
        "--format",
        choices=("text", "json", "github"),
        default="text",
        help="output format (default: text); github prints workflow annotations",
    )
    scan.add_argument(
        "--exclude",
        metavar="GLOB",
        action="append",
        default=[],
        help=(
            "skip paths that match; repeatable. With a slash it matches the relative path, "
            "without one it matches any file or folder name"
        ),
    )
    scan.add_argument(
        "--ignore",
        metavar="VARS",
        action="append",
        default=[],
        help="comma-separated variable names to leave out of the report; repeatable",
    )
    scan.add_argument(
        "--fail-on",
        choices=("undocumented", "all", "none"),
        default="undocumented",
        help=(
            "when to exit with code 1: undocumented (default) or all findings; "
            "none always exits 0"
        ),
    )
    scan.set_defaults(func=_cmd_scan)

    sync = sub.add_parser(
        "sync",
        help="append undocumented variables to the env template",
        description=(
            "Append the variables the code reads and the template lacks, "
            "as empty KEY= lines under a comment. Running it twice changes nothing."
        ),
    )
    sync.add_argument("path", nargs="?", default=".", help="project directory (default: .)")
    sync.add_argument(
        "--template",
        metavar="FILE",
        help="env template to update (default: first one found in the project root)",
    )
    sync.add_argument(
        "--exclude",
        metavar="GLOB",
        action="append",
        default=[],
        help="skip paths that match; repeatable",
    )
    sync.add_argument(
        "--ignore",
        metavar="VARS",
        action="append",
        default=[],
        help="comma-separated variable names to skip; repeatable",
    )
    sync.add_argument(
        "--dry-run",
        action="store_true",
        help="print the variables that would be added, without writing",
    )
    sync.set_defaults(func=_cmd_sync)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args_list = list(sys.argv[1:] if argv is None else argv)
    if not args_list:
        args_list = ["scan"]
    elif args_list[0] not in SUBCOMMANDS and args_list[0] not in HELP_FLAGS:
        args_list = ["scan", *args_list]
    args = build_parser().parse_args(args_list)
    try:
        return args.func(args)
    except CliError as error:
        print(f"envgaps: error: {error}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0
