"""Per-language env-read patterns and comment stripping."""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

# Source file extension -> language family.
EXTENSIONS: Dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "javascript",
    ".tsx": "javascript",
    ".mts": "javascript",
    ".cts": "javascript",
    ".vue": "javascript",
    ".svelte": "javascript",
    ".go": "go",
    ".rb": "ruby",
    ".rs": "rust",
}

# Every pattern has a named group "name" with the variable name.
PATTERNS: Dict[str, List[re.Pattern]] = {
    "python": [
        re.compile(
            r"""(?:\bos\.environ(?:\.(?:get|pop|setdefault))?\s*[\[(]"""
            r"""|\b(?:os\.)?getenv\s*\("""
            r"""|\benviron(?:\.(?:get|pop|setdefault))?\s*[\[(])"""
            r"""\s*(?P<q>['"])(?P<name>[A-Za-z_][A-Za-z0-9_]*)(?P=q)"""
        ),
    ],
    "javascript": [
        re.compile(
            r"""\b(?:process|import\.meta|Bun)\.env\.(?P<name>[A-Za-z_][A-Za-z0-9_]*)"""
        ),
        re.compile(
            r"""\b(?:process|import\.meta|Bun)\.env\s*\[\s*(?P<q>['"])"""
            r"""(?P<name>[A-Za-z_][A-Za-z0-9_]*)(?P=q)\s*\]"""
        ),
        re.compile(
            r"""\bDeno\.env\.get\(\s*(?P<q>['"])(?P<name>[A-Za-z_][A-Za-z0-9_]*)(?P=q)"""
        ),
    ],
    "go": [
        re.compile(
            r"""\bos\.(?:Getenv|LookupEnv)\(\s*(?P<q>["`])(?P<name>[A-Za-z_][A-Za-z0-9_]*)(?P=q)"""
        ),
    ],
    "ruby": [
        re.compile(
            r"""\bENV(?:\.fetch)?\s*[\[(]\s*(?P<q>['"])(?P<name>[A-Za-z_][A-Za-z0-9_]*)(?P=q)"""
        ),
    ],
    "rust": [
        re.compile(r'\b(?:std::)?env::var(?:_os)?\(\s*"(?P<name>[A-Za-z_][A-Za-z0-9_]*)"'),
        re.compile(r'\b(?:std::)?option_env!\(\s*"(?P<name>[A-Za-z_][A-Za-z0-9_]*)"'),
    ],
}


def _strip_hash_comments(text: str, language: str) -> str:
    """Blank out comments (and Python docstrings), keeping newlines and offsets."""
    out = list(text)
    i, n = 0, len(text)
    quote = ""
    while i < n:
        ch = text[i]
        if quote:
            if len(quote) == 1 and ch == "\\":
                i += 2
                continue
            if text.startswith(quote, i):
                if len(quote) == 3:
                    for j in range(i, i + 3):
                        out[j] = " "
                i += len(quote)
                quote = ""
                continue
            if len(quote) == 3:
                if ch != "\n":
                    out[i] = " "
            elif ch == "\n":
                quote = ""
            i += 1
            continue
        if language == "python" and (text.startswith('"""', i) or text.startswith("'''", i)):
            quote = text[i : i + 3]
            for j in range(i, i + 3):
                out[j] = " "
            i += 3
            continue
        if ch in ("'", '"'):
            quote = ch
            i += 1
            continue
        if ch == "#":
            j = text.find("\n", i)
            if j == -1:
                j = n
            for k in range(i, j):
                out[k] = " "
            i = j
            continue
        i += 1
    return "".join(out)


def _strip_slash_comments(text: str) -> str:
    """Blank out // and /* */ comments, keeping newlines and offsets."""
    out = list(text)
    i, n = 0, len(text)
    quote = ""
    while i < n:
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = ""
            elif quote != "`" and ch == "\n":
                quote = ""
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            i += 1
            continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            if j == -1:
                j = n
            for k in range(i, j):
                out[k] = " "
            i = j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j == -1 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
            continue
        i += 1
    return "".join(out)


def strip_comments(text: str, language: str) -> str:
    """Return the text with comments replaced by spaces, so line numbers hold."""
    if language in ("python", "ruby"):
        return _strip_hash_comments(text, language)
    return _strip_slash_comments(text)


def scan_text(text: str, language: str) -> List[Tuple[str, int]]:
    """Return (variable, line) pairs for the env reads in a source text."""
    cleaned = strip_comments(text, language)
    found: List[Tuple[str, int]] = []
    for pattern in PATTERNS.get(language, []):
        for match in pattern.finditer(cleaned):
            line = cleaned.count("\n", 0, match.start()) + 1
            found.append((match.group("name"), line))
    found.sort(key=lambda item: (item[1], item[0]))
    return found
