#!/usr/bin/env python3
"""Validate SKILL.md frontmatter and relative reference links across all skills."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"

EXPECTED_SKILLS = {
    "ic-design-research",
    "hdl-verification",
    "ai-paper-research",
    "analog-ic-research",
    "analog-layout-flow",
    "virtuoso-ic-design",
    "verilog-ams-veriloga",
    "rf-wakeup-receiver",
    "circuit-schematic",
    "cadence-copilot-operations",
    "ic-ai-tool-evaluation",
}

LINK_RE = re.compile(r"\[[^\]]+\]\(((?:references|scripts|examples)/[^)#\s]+)\)")


def parse_frontmatter(text: str) -> dict[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise AssertionError("missing opening YAML frontmatter delimiter '---'")
    end = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end = idx
            break
    if end is None:
        raise AssertionError("missing closing YAML frontmatter delimiter '---'")

    data: dict[str, str] = {}
    i = 1
    while i < end:
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if ":" not in line:
            i += 1
            continue
        key, val = line.split(":", 1)
        key = key.strip()
        val = val.strip()
        if val in (">", "|", ">-", "|-"):
            block: list[str] = []
            i += 1
            while i < end and (lines[i].startswith("  ") or not lines[i].strip()):
                block.append(lines[i].strip())
                i += 1
            data[key] = " ".join(part for part in block if part)
        else:
            data[key] = val.strip("\"'")
            i += 1
    return data


class TestSkillsMetadata(unittest.TestCase):
    def test_expected_skills_present(self):
        found = {p.name for p in SKILLS_DIR.iterdir() if p.is_dir()}
        self.assertEqual(found, EXPECTED_SKILLS)

    def test_frontmatter_and_links(self):
        for skill_name in sorted(EXPECTED_SKILLS):
            skill_dir = SKILLS_DIR / skill_name
            skill_md = skill_dir / "SKILL.md"
            with self.subTest(skill=skill_name):
                self.assertTrue(skill_md.is_file(), f"missing {skill_md}")
                text = skill_md.read_text(encoding="utf-8")
                fm = parse_frontmatter(text)
                self.assertEqual(fm.get("name"), skill_name)
                desc = fm.get("description", "")
                self.assertTrue(desc, f"empty description in {skill_name}")
                self.assertLessEqual(len(desc), 1024, f"description too long in {skill_name}")

                for md_file in skill_dir.rglob("*.md"):
                    md_text = md_file.read_text(encoding="utf-8")
                    for rel in LINK_RE.findall(md_text):
                        target = skill_dir / rel
                        self.assertTrue(target.exists(), f"{md_file} references missing {rel}")


if __name__ == "__main__":
    unittest.main()
