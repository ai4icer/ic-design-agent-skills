#!/usr/bin/env python3
"""Summarize an EDA log: error/warning counts and timing slack lines.

Usage: eda_log_scan.py <logfile> [max_lines_per_section]
"""
import re
import sys
from collections import Counter
from pathlib import Path

PATTERNS = {
    "error": re.compile(r"\b(error|fatal|critical warning)\b", re.I),
    "warning": re.compile(r"\bwarning\b", re.I),
    "slack": re.compile(r"\b(WNS|TNS|slack)\b", re.I),
    "timing_fail": re.compile(r"(timing.*(fail|violat)|negative slack)", re.I),
}


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__.strip())
        return 2
    path = Path(sys.argv[1])
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    if not path.is_file():
        print(f"Not a file: {path}")
        return 2
    counts: Counter = Counter()
    hits: dict[str, list[str]] = {name: [] for name in PATTERNS}
    total = 0
    with path.open(errors="replace") as fh:
        for lineno, line in enumerate(fh, 1):
            total = lineno
            for name, pattern in PATTERNS.items():
                if pattern.search(line):
                    counts[name] += 1
                    if len(hits[name]) < limit:
                        hits[name].append(f"{lineno}: {line.rstrip()[:200]}")
    print(f"{path}: {total} lines")
    for name in PATTERNS:
        print(f"{name}: {counts[name]}")
    for name in ("error", "timing_fail", "slack", "warning"):
        if hits[name]:
            print(f"\n-- {name} (first {len(hits[name])}) --")
            print("\n".join(hits[name]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
