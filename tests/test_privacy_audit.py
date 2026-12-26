#!/usr/bin/env python3
"""Offline tests for scripts/privacy_audit.py.

Run: python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import sys
import tempfile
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
            "key: -----BEGIN OPENSSH PRIVATE KEY-----",  # privacy-audit: ignore
            "mail: alice@corp-secret.org",  # privacy-audit: ignore
        ])
        rules = {f["rule"] for f in privacy_audit.scan_text(sample, "fixture.txt", "public")}
        for expected in (
            "foundry_pdk",
            "local_path",
            "private_ipv4",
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

    def test_extra_patterns_catch_person_specific_identifiers(self):
        # Synthetic identifiers only: real ones belong in a local,
        # uncommitted extra-patterns file, never in this repository.
        with tempfile.TemporaryDirectory() as d:
            extra = Path(d) / "extra.txt"
            extra.write_text("# local only\nmy_host\tworkstation-42\nsecret-project\n",
                             encoding="utf-8")
            rules = privacy_audit.load_extra_rules(extra)
        sample = "host: workstation-42\nrepo: secret-project\n"
        found = {f["rule"] for f in privacy_audit.scan_text(
            sample, "fixture.txt", "public", extra_rules=rules)}
        self.assertEqual(found, {"my_host", "extra_pattern_3"})

    def test_extra_patterns_invalid_regex_does_not_echo_pattern(self):
        with tempfile.TemporaryDirectory() as d:
            extra = Path(d) / "extra.txt"
            extra.write_text("([unclosed-secret\n", encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                privacy_audit.load_extra_rules(extra)
        self.assertNotIn("unclosed-secret", str(ctx.exception))

    def test_extra_patterns_file_inside_tree_is_refused(self):
        with self.assertRaises(SystemExit) as ctx:
            privacy_audit.main(["--extra-patterns",
                                str(REPO_ROOT / "extra.txt"), str(REPO_ROOT)])
        self.assertEqual(ctx.exception.code, 2)

    def test_repository_is_clean(self):
        findings = privacy_audit.scan_repo(REPO_ROOT, profile="public")
        self.assertEqual(findings, [], msg=f"Privacy audit findings: {findings[:10]}")


if __name__ == "__main__":
    unittest.main()
