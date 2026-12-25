#!/usr/bin/env python3
"""Offline tests for skills/circuit-schematic/scripts/schematic.py."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "skills" / "circuit-schematic"
SCRIPT = SKILL_DIR / "scripts" / "schematic.py"
EXAMPLES = SKILL_DIR / "examples"


def _has_pillow() -> bool:
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        return False


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def _skill_parens_balanced(text: str) -> bool:
    depth = 0
    in_str = False
    esc = False
    for line in text.splitlines():
        for ch in line:
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == ";":
                break
            if ch == '"':
                in_str = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth < 0:
                    return False
    return depth == 0 and not in_str


class TestCircuitSchematic(unittest.TestCase):
    def test_valid_examples_pass_check(self):
        for name in ("rc_lpf.json", "cs_amp.json", "miller_ota.json"):
            with self.subTest(example=name):
                proc = _run("check", "--json", str(EXAMPLES / name))
                self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
                data = json.loads(proc.stdout)
                self.assertTrue(data["ok"])
                self.assertEqual(data["stats"]["errors"], 0)

    def test_bad_floating_fails_check(self):
        proc = _run("check", "--json", str(EXAMPLES / "bad_floating.json"))
        self.assertNotEqual(proc.returncode, 0)
        data = json.loads(proc.stdout)
        self.assertFalse(data["ok"])
        self.assertGreater(data["stats"]["errors"], 0)

    def test_draw_outputs(self):
        if not _has_pillow():
            self.skipTest("Pillow not installed in test environment")
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("rc_lpf.json", "miller_ota.json"):
                with self.subTest(example=name):
                    out_dir = Path(tmp) / Path(name).stem
                    proc = _run("draw", str(EXAMPLES / name), "-o", str(out_dir))
                    self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
                    stem = Path(name).stem
                    for ext in (".svg", ".png", ".report.md"):
                        artifact = out_dir / f"{stem}{ext}"
                        self.assertTrue(artifact.is_file(), f"missing {artifact}")
                        self.assertGreater(artifact.stat().st_size, 0)

    def test_skill_export_default_and_custom_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            default_il = tmp_path / "rc_default.il"
            proc = _run("skill", str(EXAMPLES / "rc_lpf.json"), "-l", "demoLib", "-c", "rc_lpf", "-o", str(default_il))
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            raw = default_il.read_bytes()
            self.assertNotIn(b"\r", raw)
            self.assertTrue(_skill_parens_balanced(raw.decode("utf-8")))

            map_path = tmp_path / "sym_map.json"
            map_path.write_text(json.dumps({
                "resistor": {"lib": "analogLib", "cell": "res"},
                "capacitor": {"lib": "analogLib", "cell": "cap"},
            }), encoding="utf-8")
            mapped_il = tmp_path / "rc_mapped.il"
            proc2 = _run(
                "skill", str(EXAMPLES / "rc_lpf.json"),
                "-l", "demoLib", "-c", "rc_lpf",
                "--map", str(map_path),
                "-o", str(mapped_il),
            )
            self.assertEqual(proc2.returncode, 0, msg=proc2.stdout + proc2.stderr)
            raw2 = mapped_il.read_bytes()
            self.assertNotIn(b"\r", raw2)
            text2 = raw2.decode("utf-8")
            self.assertTrue(_skill_parens_balanced(text2))
            self.assertIn('"analogLib" "res"', text2)
            self.assertIn('"analogLib" "cap"', text2)

            # Verify custom pin_offsets / orient override works without hardcoded PDKs.
            ota_map = tmp_path / "ota_map.json"
            ota_map.write_text(json.dumps({
                "nmos": {
                    "lib": "open_pdk",
                    "cell": "nmos_demo",
                    "orient": "R0",
                    "pin_offsets": {"G": [0.0, 0.0], "D": [0.25, 0.1875], "S": [0.25, -0.1875]},
                },
                "pmos": {
                    "lib": "open_pdk",
                    "cell": "pmos_demo",
                    "orient": "R0",
                    "pin_offsets": {"G": [0.0, 0.0], "S": [0.25, 0.1875], "D": [0.25, -0.1875]},
                },
                "capacitor": {"lib": "analogLib", "cell": "cap"},
            }), encoding="utf-8")
            ota_il = tmp_path / "ota_mapped.il"
            proc3 = _run(
                "skill", str(EXAMPLES / "miller_ota.json"),
                "-l", "demoLib", "-c", "miller_ota",
                "--map", str(ota_map),
                "-o", str(ota_il),
            )
            self.assertEqual(proc3.returncode, 0, msg=proc3.stdout + proc3.stderr)
            raw3 = ota_il.read_bytes()
            self.assertNotIn(b"\r", raw3)
            text3 = raw3.decode("utf-8")
            self.assertTrue(_skill_parens_balanced(text3))
            self.assertIn('"open_pdk" "nmos_demo"', text3)
            self.assertIn('"open_pdk" "pmos_demo"', text3)


if __name__ == "__main__":
    unittest.main()
