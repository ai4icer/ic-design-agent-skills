#!/usr/bin/env python3
"""Unit tests for skills/analog-layout-flow/scripts/verify_review_manifest.py."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_ROOT = REPO_ROOT / "skills" / "analog-layout-flow"
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

import verify_review_manifest as vrm  # noqa: E402


class TestAnalogLayoutFlowValidator(unittest.TestCase):
    def setUp(self):
        self.demo_dir = SKILL_ROOT / "examples" / "diff_amp_demo"
        self.manifest = self.demo_dir / "DIFF_AMP_DEMO_agent_review_manifest.json"
        self.report = self.demo_dir / "DIFF_AMP_DEMO_agent_review_report.md"
        self.response = self.demo_dir / "DIFF_AMP_DEMO_review_response_and_verification.md"
        self.pex_report = self.demo_dir / "DIFF_AMP_DEMO.pex.report"

    def test_demo_deliverables_pass(self):
        errors, gids, hashes, ps = vrm.validate_deliverables(
            manifest_path=self.manifest,
            report_path=self.report,
            response_path=self.response,
            pex_report_path=self.pex_report,
            expected_gids=6,
            expected_cases=3,
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(gids), 6)
        self.assertEqual(len(hashes), 5)
        self.assertTrue(ps["all_zero_errors"])

    def test_utf8_bom_inputs_pass(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            bom_manifest = td_path / "m.json"
            bom_report = td_path / "r.md"
            bom_manifest.write_bytes(b"\xef\xbb\xbf" + self.manifest.read_bytes())
            bom_report.write_bytes(b"\xef\xbb\xbf" + self.report.read_bytes())
            errors, *_ = vrm.validate_deliverables(bom_manifest, bom_report)
            self.assertEqual(errors, [])

    def test_detects_forbidden_overconfident_phrase(self):
        with tempfile.TemporaryDirectory() as td:
            bad_report = Path(td) / "bad.md"
            bad_report.write_text(
                self.report.read_text(encoding="utf-8") + "\n结论：衬底已彻底隔离，风险已清零。\n",
                encoding="utf-8",
            )
            errors, *_ = vrm.validate_deliverables(self.manifest, bad_report)
            joined = "\n".join(errors)
            self.assertIn("彻底隔离", joined)
            self.assertIn("风险已清零", joined)

    def test_detects_missing_hash_in_report(self):
        with tempfile.TemporaryDirectory() as td:
            bad_report = Path(td) / "no_pxi_hash.md"
            txt = self.report.read_text(encoding="utf-8").replace("5" * 64, "0" * 64)
            bad_report.write_text(txt, encoding="utf-8")
            errors, *_ = vrm.validate_deliverables(self.manifest, bad_report)
            self.assertTrue(any("pex_netlist_pxi" in e for e in errors))

    def test_detects_null_in_postsim_results(self):
        with tempfile.TemporaryDirectory() as td:
            bad_man = Path(td) / "bad.json"
            data = json.loads(self.manifest.read_text(encoding="utf-8"))
            data["postsim_verification"]["results"]["broken_case"] = None
            bad_man.write_text(json.dumps(data), encoding="utf-8")
            errors, *_ = vrm.validate_deliverables(bad_man, self.report)
            self.assertTrue(any("null" in e for e in errors))

    def test_detects_missing_gid_vs_pex_report(self):
        with tempfile.TemporaryDirectory() as td:
            bad_man = Path(td) / "short_gids.json"
            data = json.loads(self.manifest.read_text(encoding="utf-8"))
            data["pex_report_all_gids"].pop()
            bad_man.write_text(json.dumps(data), encoding="utf-8")
            errors, *_ = vrm.validate_deliverables(
                bad_man, self.report, pex_report_path=self.pex_report
            )
            self.assertTrue(any("Raw pex.report has 6 GIDs, manifest has 5" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
