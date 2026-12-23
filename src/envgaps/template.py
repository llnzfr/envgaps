"""Read an env template such as .env.example."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

# Template names looked for in the project root, in this order.
TEMPLATE_NAMES = (".env.example", ".env.sample", ".env.template", ".env.dist")
KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass(frozen=True)
class Entry:
    """One KEY=VALUE line of the template."""

    name: str
    value: str
    line: int


def parse_template(text: str) -> List[Entry]:
    """Return the entries of an env template in file order, duplicates included."""
    entries: List[Entry] = []
    if text.startswith("\ufeff"):
        text = text[1:]
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        if "=" in line:
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
        else:
            key, value = line, ""
        if not KEY_RE.match(key):
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        entries.append(Entry(name=key, value=value, line=number))
    return entries


def find_template(root: Path) -> Optional[Path]:
    """Return the first template file present in the project root, if any."""
    for name in TEMPLATE_NAMES:
        candidate = root / name
        if candidate.is_file():
            return candidate
    return None
