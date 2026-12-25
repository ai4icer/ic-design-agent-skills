#!/usr/bin/env python3
"""Zero-dependency privacy and secret scanner for agent skill repositories.

Usage:
    python3 scripts/privacy_audit.py [--profile public|private] [root_dir]
    python3 scripts/privacy_audit.py --profile public . --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Iterable

SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules"}
SKIP_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico",
    ".pdf", ".pyc", ".pyo", ".so", ".dylib", ".dll", ".exe",
    ".zip", ".tar", ".gz", ".gds", ".oa",
}
IGNORE_MARKER = "privacy-audit: ignore"

# Patterns shared across both public and private profiles.
COMMON_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("api_key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("cn_id_number", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")),
    ("foundry_pdk", re.compile(r"\b(?:tsmc\w*|smic\w*|umc\w*|gf(?:12|14|22|28|40|65)\w*|nch_mac|pch_mac)\b", re.IGNORECASE)),
    ("personal_host_or_user", re.compile(r"\b(?:riley63|userone|xunipc|cage-vm|cage-vmware)\b", re.IGNORECASE)),
]

# Additional rules strictly enforced on public repositories.
PUBLIC_ONLY_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("campus_domain", re.compile(r"\b(?:libproxy\.fudan|vpn\.pku|iaaa\.pku|thesis\.fudan|thesis\.lib\.pku|drm\.fudan)\b", re.IGNORECASE)),
    ("campus_name", re.compile(r"(?i)\b(?:fudan|peking\s+university|pku)\b|复旦|北大|北京大学")),
    ("personal_infra_word", re.compile(r"\b(?:Cage|DSH|Muse)\b")),
    ("local_path", re.compile(r"/home/[A-Za-z0-9_.-]+|/Users/[A-Za-z0-9_.-]+|/e/Project|[C-Z]:\\")),
    ("private_ipv4", re.compile(r"\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b")),
]

# Additional rules for private backups (still forbid hardcoded local paths / LAN IPs).
PRIVATE_ONLY_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("hardcoded_local_path", re.compile(r"E:\\Project\\AI\\Cage|/e/Project/AI/Cage|D:\\Software\\Umi-OCR_Paddle_v2\.1\.5|/home/riley63|/home/userone|/Users/[A-Za-z0-9_.-]+", re.IGNORECASE)),
    ("private_ipv4", re.compile(r"\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b")),
    ("hardcoded_password", re.compile(r"(?i)\b(?:password|passwd|cookie|token)\s*[:=]\s*['\"][^'\"<>{}\s]{8,}['\"]")),
]

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
ALLOWED_EMAIL_DOMAINS = (
    "@users.noreply.github.com",
    "@example.com",
    "@example.org",
    "@ieee.org",
)


def _rules_for(profile: str) -> list[tuple[str, re.Pattern[str]]]:
    if profile == "public":
        return COMMON_RULES + PUBLIC_ONLY_RULES
    if profile == "private":
        return COMMON_RULES + PRIVATE_ONLY_RULES
    raise ValueError(f"unknown profile: {profile!r}")


def _iter_files(root: Path) -> Iterable[Path]:
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.suffix.lower() in SKIP_SUFFIXES:
            continue
        yield path


def _redact(text: str) -> str:
    return re.sub(r"[A-Za-z0-9_-]{24,}", "<REDACTED>", text.strip())[:140]


def scan_text(text: str, rel_path: str = "<string>", profile: str = "public") -> list[dict]:
    """Scan a single text buffer and return structured findings."""
    rules = _rules_for(profile)
    findings: list[dict] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if IGNORE_MARKER in line:
            continue
        for rule_name, rx in rules:
            m = rx.search(line)
            if m:
                findings.append({
                    "file": rel_path,
                    "line": lineno,
                    "rule": rule_name,
                    "match": _redact(m.group(0)),
                    "excerpt": _redact(line),
                })
        for m in EMAIL_RE.finditer(line):
            addr = m.group(0)
            if not addr.lower().endswith(ALLOWED_EMAIL_DOMAINS):
                findings.append({
                    "file": rel_path,
                    "line": lineno,
                    "rule": "email",
                    "match": _redact(addr),
                    "excerpt": _redact(line),
                })
    return findings


def scan_repo(root: Path | str, profile: str = "public") -> list[dict]:
    """Scan all eligible text files under root."""
    root_path = Path(root).resolve()
    self_rel = None
    try:
        self_rel = str(Path(__file__).resolve().relative_to(root_path))
    except ValueError:
        pass

    findings: list[dict] = []
    for path in _iter_files(root_path):
        rel = str(path.relative_to(root_path))
        if rel == self_rel:
            continue
        if path.stat().st_size > 1_000_000:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        findings.extend(scan_text(text, rel_path=rel, profile=profile))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit repository for secrets, PDKs, and personal metadata.")
    parser.add_argument("root", nargs="?", default=".", help="Directory to scan (default: .)")
    parser.add_argument("--profile", choices=("public", "private"), default="public")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    findings = scan_repo(args.root, profile=args.profile)
    if args.json:
        print(json.dumps({"profile": args.profile, "count": len(findings), "findings": findings}, ensure_ascii=False, indent=2))
    else:
        if not findings:
            print(f"PRIVACY AUDIT PASS ({args.profile}): 0 findings")
        else:
            print(f"PRIVACY AUDIT FAIL ({args.profile}): {len(findings)} findings")
            for f in findings:
                print(f"  {f['file']}:{f['line']} [{f['rule']}] {f['match']}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
