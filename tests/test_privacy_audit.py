#!/usr/bin/env python3
"""Offline tests for scripts/privacy_audit.py.

Run: python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import privacy_audit  # noqa: E402


class TestPrivacyAudit(unittest.TestCase):
    def test_catches_public_leaks(self):
        sample = "\n".join([
            "model lib: tsmcN65 nch_mac",  # privacy-audit: ignore
            "path: /home/someone/work",  # privacy-audit: ignore
            "ip: 192.168.10.20",  # privacy-audit: ignore
            "campus: libproxy.fudan.edu.cn",  # privacy-audit: ignore
            "host: cage-vmware",  # privacy-audit: ignore
            "key: -----BEGIN OPENSSH PRIVATE KEY-----",  # privacy-audit: ignore
            "mail: alice@corp-secret.org",  # privacy-audit: ignore
        ])
        rules = {f["rule"] for f in privacy_audit.scan_text(sample, "fixture.txt", "public")}
        for expected in (
            "foundry_pdk",
            "local_path",
            "private_ipv4",
            "campus_domain",
            "personal_host_or_user",
            "private_key",
            "email",
        ):
            self.assertIn(expected, rules)

    def test_allows_clean_text_and_noreply_email(self):
        sample = (
            "Use <PDK_LIB>/<nmos_cell> with analogLib/res and standard SSH alias <ssh-alias>.\n"
            "Maintainer: ai4ic <45914755+ai4icer@users.noreply.github.com>\n"
        )
        self.assertEqual(privacy_audit.scan_text(sample, "clean.md", "public"), [])

    def test_ignore_marker_skips_line(self):
        sample = "tsmcN65 example line  # privacy-audit: ignore\n"
        self.assertEqual(privacy_audit.scan_text(sample, "fixture.py", "public"), [])

    def test_repository_is_clean(self):
        findings = privacy_audit.scan_repo(REPO_ROOT, profile="public")
        self.assertEqual(findings, [], msg=f"Privacy audit findings: {findings[:10]}")


if __name__ == "__main__":
    unittest.main()
