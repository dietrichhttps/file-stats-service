from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Dict, List


DIGITS: List[str] = [str(i) for i in range(10)]


def empty_counts() -> Dict[str, int]:
    return {d: 0 for d in DIGITS}


def count_digits(content: str) -> Dict[str, int]:
    counter = Counter(ch for ch in content if ch in DIGITS)
    return {d: counter.get(d, 0) for d in DIGITS}


def count_digits_in_file(path: Path) -> Dict[str, int]:
    text = path.read_text(encoding="utf-8").strip()
    return count_digits(text)


def merge_counts(total: Dict[str, int], part: Dict[str, int]) -> Dict[str, int]:
    return {d: total.get(d, 0) + part.get(d, 0) for d in DIGITS}
