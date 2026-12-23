"""Compare code usages with template entries and render the result."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

from .scanner import Usage
from .template import Entry


@dataclass(frozen=True)
class Duplicate:
    """A key that appears more than once in the template."""

    name: str
    entries: List[Entry]

    @property
    def conflict(self) -> bool:
        """True when the repeated key has more than one distinct value."""
        return len({entry.value for entry in self.entries}) > 1


@dataclass
class Report:
    template: str
    scanned_files: int
    undocumented: List[Tuple[str, List[Usage]]]
    unused: List[str]
    duplicates: List[Duplicate]

    @property
    def clean(self) -> bool:
        return not self.undocumented and not self.unused and not self.duplicates


def build_report(
    usages: Sequence[Usage],
    entries: Sequence[Entry],
    template: str,
    scanned_files: int,
    ignores: Sequence[str] = (),
) -> Report:
    """Classify env reads and template entries into the three finding kinds."""
    ignored = set(ignores)
    by_name: Dict[str, List[Usage]] = {}
    for usage in usages:
        if usage.name in ignored:
            continue
        by_name.setdefault(usage.name, []).append(usage)
    documented: Dict[str, List[Entry]] = {}
    for entry in entries:
        if entry.name in ignored:
            continue
        documented.setdefault(entry.name, []).append(entry)
    undocumented = [
        (name, sorted(by_name[name], key=lambda u: (u.file, u.line)))
        for name in sorted(by_name)
        if name not in documented
    ]
    unused = sorted(name for name in documented if name not in by_name)
    duplicates = [
        Duplicate(name=name, entries=documented[name])
        for name in sorted(documented)
        if len(documented[name]) > 1
    ]
    return Report(
        template=template,
        scanned_files=scanned_files,
        undocumented=undocumented,
        unused=unused,
        duplicates=duplicates,
    )


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def format_text(report: Report) -> str:
    """Human-readable report, ASCII only so any console can print it."""
    if report.clean:
        return (
            f"envgaps: no drift between the code and {report.template} "
            f"({_plural(report.scanned_files, 'file')} scanned)"
        )
    lines: List[str] = [f"envgaps: {report.template} vs {_plural(report.scanned_files, 'file')}"]
    if report.undocumented:
        lines.append("")
        lines.append(
            f"Undocumented ({len(report.undocumented)}): read in code, missing from {report.template}"
        )
        for name, usages in report.undocumented:
            lines.append(f"  {name}")
            for usage in usages:
                lines.append(f"    {usage.file}:{usage.line}")
    if report.unused:
        lines.append("")
        lines.append(
            f"Unused ({len(report.unused)}): in {report.template}, not read in the scanned code"
        )
        for name in report.unused:
            lines.append(f"  {name}")
    if report.duplicates:
        lines.append("")
        lines.append(f"Duplicates ({len(report.duplicates)}): repeated in {report.template}")
        for dup in report.duplicates:
            where = ", ".join(str(entry.line) for entry in dup.entries)
            extra = ", different values" if dup.conflict else ""
            lines.append(f"  {dup.name} (lines {where}{extra})")
    summary: List[str] = []
    if report.undocumented:
        summary.append(f"{len(report.undocumented)} undocumented")
    if report.unused:
        summary.append(f"{len(report.unused)} unused")
    if report.duplicates:
        summary.append(f"{len(report.duplicates)} duplicate" + ("" if len(report.duplicates) == 1 else "s"))
    lines.append("")
    lines.append(", ".join(summary))
    if report.undocumented:
        lines.append("Add the missing keys to the template with: envgaps sync")
    return "\n".join(lines)


def format_json(report: Report) -> str:
    """Machine-readable report for scripts and CI."""
    payload = {
        "template": report.template,
        "scanned_files": report.scanned_files,
        "summary": {
            "undocumented": len(report.undocumented),
            "unused": len(report.unused),
            "duplicates": len(report.duplicates),
        },
        "undocumented": [
            {
                "name": name,
                "usages": [{"file": usage.file, "line": usage.line} for usage in usages],
            }
            for name, usages in report.undocumented
        ],
        "unused": list(report.unused),
        "duplicates": [
            {
                "name": dup.name,
                "lines": [entry.line for entry in dup.entries],
                "conflict": dup.conflict,
            }
            for dup in report.duplicates
        ],
    }
    return json.dumps(payload, indent=2)


def format_github(report: Report) -> str:
    """GitHub Actions workflow annotations, one per finding."""
    if report.clean:
        return f"envgaps: no drift between the code and {report.template}"
    lines: List[str] = []
    for name, usages in report.undocumented:
        first = usages[0]
        more = f" (and {len(usages) - 1} more)" if len(usages) > 1 else ""
        lines.append(
            f"::error file={first.file},line={first.line},title=Undocumented env var::"
            f"{name} is read in code{more} but missing from {report.template}"
        )
    for name in report.unused:
        lines.append(
            f"::warning title=Unused env var::{name} is in {report.template} "
            "but the scanned code never reads it"
        )
    for dup in report.duplicates:
        where = ", ".join(str(entry.line) for entry in dup.entries)
        extra = " with different values" if dup.conflict else ""
        lines.append(
            f"::warning title=Duplicate env var::{dup.name} appears on lines {where} "
            f"of {report.template}{extra}"
        )
    lines.append(
        f"envgaps: {_plural(len(report.undocumented), 'undocumented')}, "
        f"{len(report.unused)} unused, {_plural(len(report.duplicates), 'duplicate')}"
    )
    return "\n".join(lines)
