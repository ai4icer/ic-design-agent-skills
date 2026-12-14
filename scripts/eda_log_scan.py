#!/usr/bin/env python3
"""Summarize an EDA log: error/warning counts and timing slack lines.

Usage: eda_log_scan.py <logfile> [max_lines_per_section] [--json]
       [--fail-on-error]

Exit codes: 0 ok, 1 errors found with --fail-on-error, 2 usage/file error.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

PATTERNS = {
    "error": re.compile(r"\b(error|fatal|critical warning)\b", re.I),
    # Negative lookbehind: "critical warning" is an error, not also a warning.
    "warning": re.compile(r"(?<!critical )\bwarning\b", re.I),
    "slack": re.compile(r"\b(WNS|TNS|slack)\b", re.I),
    "timing_fail": re.compile(r"(timing.*(fail|violat)|negative slack)", re.I),
}


def scan_log(path, limit=20):
    """Scan a log file; return {lines, counts, hits}. Pure, unit-testable."""
    if limit < 0:
        raise ValueError("limit must be >= 0")
    counts: Counter = Counter()
    hits = {name: [] for name in PATTERNS}
    total = 0
    with Path(path).open(errors="replace") as fh:
        for lineno, line in enumerate(fh, 1):
            total = lineno
            for name, pattern in PATTERNS.items():
                if pattern.search(line):
                    counts[name] += 1
                    if len(hits[name]) < limit:
                        hits[name].append(f"{lineno}: {line.rstrip()[:200]}")
    return {"lines": total,
            "counts": {name: counts[name] for name in PATTERNS},
            "hits": hits}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Summarize an EDA log: error/warning counts, timing slack")
    ap.add_argument("logfile")
    ap.add_argument("max_lines_per_section", nargs="?", type=int, default=20,
                    help="max sample lines per section, >= 0 (default 20)")
    ap.add_argument("--json", action="store_true",
                    help="machine-readable JSON output for agents/CI")
    ap.add_argument("--fail-on-error", action="store_true",
                    help="exit 1 if any error or timing failure is found")
    args = ap.parse_args(argv)
    if args.max_lines_per_section < 0:
        ap.error("max_lines_per_section must be >= 0")
    path = Path(args.logfile)
    if not path.is_file():
        print(f"Not a file: {path}", file=sys.stderr)
        return 2
    result = scan_log(path, args.max_lines_per_section)
    if args.json:
        print(json.dumps({"file": str(path), **result},
                         ensure_ascii=False, indent=2))
    else:
        print(f"{path}: {result['lines']} lines")
        for name in PATTERNS:
            print(f"{name}: {result['counts'][name]}")
        for name in ("error", "timing_fail", "slack", "warning"):
            if result["hits"][name]:
                print(f"\n-- {name} (first {len(result['hits'][name])}) --")
                print("\n".join(result["hits"][name]))
    if args.fail_on_error and (result["counts"]["error"]
                               or result["counts"]["timing_fail"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
