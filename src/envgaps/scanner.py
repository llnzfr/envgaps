"""Walk a project and collect every env read in its source files."""

from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator, List, Sequence, Tuple

from .patterns import EXTENSIONS, scan_text

# Folders that never hold first-party source code.
EXCLUDED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "vendor",
    "venv",
    ".venv",
    "__pycache__",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "dist",
    "build",
    ".next",
    ".nuxt",
    ".svelte-kit",
    ".output",
    ".turbo",
    ".cache",
    "coverage",
    "target",
}
MAX_FILE_BYTES = 1024 * 1024


@dataclass(frozen=True)
class Usage:
    """One env read in the code."""

    name: str
    file: str
    line: int
    language: str


def _excluded(rel: str, patterns: Sequence[str]) -> bool:
    parts = rel.split("/")
    for pattern in patterns:
        if "/" in pattern:
            if fnmatch.fnmatch(rel, pattern):
                return True
        elif any(fnmatch.fnmatch(part, pattern) for part in parts):
            return True
    return False


def iter_source_files(
    root: Path, excludes: Sequence[str] = ()
) -> Iterator[Tuple[Path, str, str]]:
    """Yield (absolute path, relative posix path, language) for each source file."""
    root = root.resolve()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if d not in EXCLUDED_DIRS and not d.startswith(".")
        )
        for filename in sorted(filenames):
            if filename.endswith(".min.js"):
                continue
            language = EXTENSIONS.get(Path(filename).suffix.lower())
            if language is None:
                continue
            full = Path(dirpath) / filename
            rel = full.relative_to(root).as_posix()
            if _excluded(rel, excludes):
                continue
            yield full, rel, language


def scan_file(path: Path, rel: str, language: str) -> List[Usage]:
    """Read one file and return its env reads; unreadable or binary files give []."""
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return []
        data = path.read_bytes()
    except OSError:
        return []
    if b"\x00" in data[:1024]:
        return []
    text = data.decode("utf-8", errors="replace")
    return [
        Usage(name=name, file=rel, line=line, language=language)
        for name, line in scan_text(text, language)
    ]


def scan_project(
    root: Path, excludes: Sequence[str] = (), ignores: Iterable[str] = ()
) -> Tuple[List[Usage], int]:
    """Return the sorted env reads in the project and the number of files scanned."""
    ignored = set(ignores)
    usages: List[Usage] = []
    files = 0
    for path, rel, language in iter_source_files(root, excludes):
        files += 1
        for usage in scan_file(path, rel, language):
            if usage.name not in ignored:
                usages.append(usage)
    usages.sort(key=lambda u: (u.name, u.file, u.line))
    return usages, files
