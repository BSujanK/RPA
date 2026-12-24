"""Finds table rows that the PDF parser ran together.

In such a row one cell holds the numbers of several rows ("93.4% 94.4% 94.8%"), so a number can no longer be matched
to its label. A quote from it would pass a word-for-word check and still say the wrong thing.
"""

import re

_NUMBER = re.compile(r"[-+−]?\$?\d[\d,]*(?:\.\d+)?[%kKMBs×x]?")
_ASIDE = re.compile(r"\([^()]*\)|\[[^\[\]]*\]|±\s*[\d.]+%?|[*†‡↑↓]")


def is_merged(cell: str) -> bool:
    text = _ASIDE.sub(" ", cell)
    text = re.sub(r"(?<=\d), (?=\d{3}\b)", ",", text)  # "1, 000" is one number that was typeset with a space
    words = text.split()
    return len(words) > 1 and all(_NUMBER.fullmatch(w) for w in words)


def split(text: str) -> tuple[str, bool]:
    """The part of a passage that can be trusted, and whether anything had to be left out."""
    kept = []
    lines = text.split("\n")
    for line in lines:
        cells = re.split(r"(?<!\\)\|", line)[1:-1] if line.startswith("|") else []
        if not any(is_merged(c) for c in cells):
            kept.append(line)
    return "\n".join(kept), len(kept) < len(lines)
