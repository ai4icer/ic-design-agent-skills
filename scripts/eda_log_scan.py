#!/usr/bin/env python3
"""Summarize an EDA log: error/warning counts and timing slack lines.

Usage: eda_log_scan.py <logfile> [max_lines_per_section] [--json]
       [--fail-on-error] [--fail-on-warning]
       Use "-" as logfile to read the log from stdin (piped EDA output).

Exit codes: 0 ok, 1 errors/timing failures found with --fail-on-error
(or warnings with --fail-on-warning), 2 usage/file error.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

# Colored EDA logs wrap keywords in ANSI escapes (e.g. "\x1b[31mError\x1b[0m"
# or worse, escapes inside the word), which defeats \b matching. Strip
# escapes before matching so colored logs scan like plain ones.
_ANSI_RE = re.compile(
    r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[@-Z\\-_]")

PATTERNS = {
    "error": re.compile(r"\b(errors?|fatals?|critical warnings?)\b", re.I),
    # Negative lookbehind: "critical warning" is an error, not also a warning.
    "warning": re.compile(r"(?<!critical )\bwarnings?\b", re.I),
    "slack": re.compile(r"\b(WNS|TNS|slack)\b", re.I),
    "timing_fail": re.compile(r"(timing.*(fail|violat)|negative slack)", re.I),
}


# Value may use scientific notation (e.g. -1.2e-3); every occurrence on a
# line counts, not just the first, so a later worse value is not missed.
# The gap between label and value is bounded and may not cross a clause
# separator, so "WNS met, clock period 10" does not report WNS = 10.
_SLACK_VALUE = {
    "wns": re.compile(
        r"\bWNS\b[^0-9+\-,;]{0,24}([+\-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+\-]?\d+)?)",
        re.I),
    "tns": re.compile(
        r"\bTNS\b[^0-9+\-,;]{0,24}([+\-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+\-]?\d+)?)",
        re.I),
}

# Summary lines such as "Total errors: 0" or "no warnings found" report
# the absence of a problem; counting them would trip --fail-on-error CI
# gates on clean runs.
_ZERO_SUMMARY = {
    "error": re.compile(
        r"\b(?:no|0|zero)\s+(?:errors?|fatal)\b"
        r"|\berrors?\s*(?:count\s*)?[:=]\s*0\b", re.I),
    "warning": re.compile(
        r"\b(?:no|0|zero)\s+warnings?\b"
        r"|\bwarnings?\s*(?:count\s*)?[:=]\s*0\b", re.I),
}


def scan_lines(lines, limit=20):
    """Scan an iterable of log lines; return {lines, counts, hits,
    slack_min}. slack_min holds the worst (smallest) numeric WNS/TNS
    value seen, or None when the log reports none — units are whatever
    the tool printed (usually ns), so compare only within one log."""
    if limit < 0:
        raise ValueError("limit must be >= 0")
    counts: Counter = Counter()
    hits = {name: [] for name in PATTERNS}
    slack_min = {"wns": None, "tns": None}
    total = 0
    for lineno, raw_line in enumerate(lines, 1):
        total = lineno
        line = _ANSI_RE.sub("", raw_line)
        for name, pattern in PATTERNS.items():
            if pattern.search(line):
                zero = _ZERO_SUMMARY.get(name)
                if zero is not None and zero.search(line):
                    continue
                counts[name] += 1
                if len(hits[name]) < limit:
                    hits[name].append(f"{lineno}: {line.rstrip()[:200]}")
        for name, pattern in _SLACK_VALUE.items():
            for m in pattern.finditer(line):
                value = float(m.group(1))
                if slack_min[name] is None or value < slack_min[name]:
                    slack_min[name] = value
    return {"lines": total,
            "counts": {name: counts[name] for name in PATTERNS},
            "hits": hits, "slack_min": slack_min}


def scan_log(path, limit=20):
    """Scan a log file; return scan_lines() result. Pure, unit-testable."""
    with Path(path).open(errors="replace") as fh:
        return scan_lines(fh, limit)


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
    ap.add_argument("--fail-on-warning", action="store_true",
                    help="exit 1 if any warning is found (implies CI gate)")
    args = ap.parse_args(argv)
    if args.max_lines_per_section < 0:
        ap.error("max_lines_per_section must be >= 0")
    if args.logfile == "-":
        result = scan_lines(sys.stdin, args.max_lines_per_section)
        label = "<stdin>"
    else:
        path = Path(args.logfile)
        if not path.is_file():
            print(f"Not a file: {path}", file=sys.stderr)
            return 2
        result = scan_log(path, args.max_lines_per_section)
        label = str(path)
    if args.json:
        print(json.dumps({"file": label, **result},
                         ensure_ascii=False, indent=2))
    else:
        print(f"{label}: {result['lines']} lines")
        for name in PATTERNS:
            print(f"{name}: {result['counts'][name]}")
        worst = {k: v for k, v in result["slack_min"].items() if v is not None}
        if worst:
            print("worst slack: " + ", ".join(
                f"{k.upper()} {v:g}" for k, v in worst.items()))
        for name in ("error", "timing_fail", "slack", "warning"):
            if result["hits"][name]:
                print(f"\n-- {name} (first {len(result['hits'][name])}) --")
                print("\n".join(result["hits"][name]))
    # A negative WNS/TNS is a timing failure even when the log never
    # spells out "negative slack" / "timing violation".
    negative_slack = any(v is not None and v < 0
                         for v in result["slack_min"].values())
    if args.fail_on_error and (result["counts"]["error"]
                               or result["counts"]["timing_fail"]
                               or negative_slack):
        return 1
    if args.fail_on_warning and result["counts"]["warning"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
