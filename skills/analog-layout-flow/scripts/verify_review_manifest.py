#!/usr/bin/env python3
"""
Reusable automated consistency validator for Analog/Mixed-Signal Agent Review deliverables.

Checks:
  1. JSON manifest covers 100% of GIDs in a Calibre *.pex.report (if provided) with exact values & no overwritten <noref> entries.
  2. All required artifact SHA-256 hashes (including PEX .pex & .pxi dependencies) exist in both JSON manifest and Markdown report.
  3. Post-layout simulation results contain zero null values and all logged cases completed with 0 errors.
  4. Markdown signoff report contains no retracted/unconditional overconfident phrases (e.g. '彻底隔离', '风险已清零', '100% 等价').
  5. Optional action closure items appear in both manifest and closure response report.

Usage:
  python verify_review_manifest.py \
    --manifest <CELL>_agent_review_manifest.json \
    --report <CELL>_agent_review_report.md \
    [--response <CELL>_review_response_and_verification.md] \
    [--pex-report <CELL>.pex.report] \
    [--expected-gids N] \
    [--expected-cases M]
"""

import argparse
import json
import re
import sys

FORBIDDEN_UNCONDITIONAL_PHRASES = (
    "彻底隔离",
    "风险已清零",
    "100% 等价",
    "所有电气特性完全一致",
    "completely isolated",
    "zero risk remaining",
)

REQUIRED_HASH_KEYS = (
    "gds",
    "cdl",
    "pex_netlist",
    "pex_netlist_pex",
    "pex_netlist_pxi",
)


def parse_pex_report(path):
    gids = []
    with open(path, encoding="utf-8-sig", errors="ignore") as f:
        for line in f:
            m = re.match(
                r"^\s*(\d+)\s+([0-9.eE+-]+)\s+([0-9.eE+-]+)\s+([0-9.eE+-]+)\s+(\S+)\s+(\S+)\s+(\S+)",
                line,
            )
            if m:
                gids.append(
                    {
                        "gid": int(m.group(1)),
                        "totalC_F": float(m.group(2)),
                        "totalCC_F": float(m.group(3)),
                        "ratioCC": float(m.group(4)),
                        "cell": m.group(5),
                        "layout_net": m.group(6),
                        "source_net": m.group(7),
                        "is_noref": m.group(7) == "<noref>",
                    }
                )
    return gids


def find_gid_array(man):
    for key in ("pex_report_all_gids", "pex_all_gids"):
        if key in man and isinstance(man[key], list):
            return key, man[key]
    for key, val in man.items():
        if re.fullmatch(r"pex_report_all_\d+_gids", key) and isinstance(val, list):
            return key, val
    return None, None


def validate_deliverables(
    manifest_path,
    report_path,
    response_path=None,
    pex_report_path=None,
    expected_gids=None,
    expected_cases=None,
):
    errors = []

    with open(manifest_path, encoding="utf-8-sig") as f:
        man = json.load(f)
    with open(report_path, encoding="utf-8-sig") as f:
        rep_txt = f.read()
    resp_txt = None
    if response_path:
        with open(response_path, encoding="utf-8-sig") as f:
            resp_txt = f.read()

    # 1. PEX GID completeness check
    gid_key, man_gids = find_gid_array(man)
    if man_gids is None:
        errors.append("Manifest missing full GID list (expected pex_report_all_gids / pex_all_gids).")
    else:
        seen_ids = [g.get("gid") for g in man_gids]
        if len(seen_ids) != len(set(seen_ids)):
            errors.append(f"Duplicate GID numbers found in {gid_key}.")
        if expected_gids is not None and len(man_gids) != expected_gids:
            errors.append(f"Expected {expected_gids} GIDs in {gid_key}, got {len(man_gids)}.")
        named_in_gids = {g["source_net"] for g in man_gids if not g.get("is_noref")}
        named_dict = man.get("pex_measured_nets", {})
        missing_named = sorted(named_in_gids - set(named_dict.keys()))
        if missing_named:
            errors.append(f"pex_measured_nets missing named source nets: {missing_named}")

        if pex_report_path:
            raw_gids = parse_pex_report(pex_report_path)
            if len(raw_gids) != len(man_gids):
                errors.append(f"Raw pex.report has {len(raw_gids)} GIDs, manifest has {len(man_gids)}.")
            else:
                for rg, mg in zip(raw_gids, man_gids):
                    for fld in ("gid", "layout_net", "source_net", "totalC_F", "totalCC_F", "ratioCC"):
                        if rg[fld] != mg.get(fld):
                            errors.append(f"GID {rg['gid']} field {fld} mismatch: raw={rg[fld]} vs man={mg.get(fld)}")

    # 2. Artifact SHA-256 check (including PEX .pex & .pxi dependencies)
    hashes = man.get("artifact_hashes_sha256", {})
    for hk in REQUIRED_HASH_KEYS:
        entry = hashes.get(hk)
        if not entry or not re.fullmatch(r"[0-9a-f]{64}", str(entry.get("sha256", ""))):
            errors.append(f"Missing or invalid 64-hex SHA-256 for artifact_hashes_sha256['{hk}'].")
        else:
            if entry["sha256"] not in rep_txt:
                errors.append(f"SHA-256 for '{hk}' not found in report Markdown.")

    # 3. Post-sim sanity check (if present)
    ps_sec = man.get("postsim_verification") or man.get("a03_postsim_verification")
    if ps_sec:
        if expected_cases is not None and ps_sec.get("total_cases_run") != expected_cases:
            errors.append(f"Expected {expected_cases} post-sim cases, got {ps_sec.get('total_cases_run')}.")
        if not ps_sec.get("all_zero_errors", False):
            errors.append("Post-sim section does not report all_zero_errors=True.")
        if "null" in json.dumps(ps_sec.get("results", {})):
            errors.append("Found null value inside post-sim results.")

    # 4. Forbidden overconfident phrases check on main report
    rep_lower = rep_txt.lower()
    for phrase in FORBIDDEN_UNCONDITIONAL_PHRASES:
        if phrase.lower() in rep_lower:
            errors.append(f"Forbidden unconditional phrase '{phrase}' found in report Markdown.")

    # 5. Closure matrix cross-check (if response report provided)
    if resp_txt is not None:
        matrix = man.get("action_closure_matrix", [])
        if not matrix:
            errors.append("Response report provided, but manifest lacks action_closure_matrix.")
        for item in matrix:
            aid = item.get("id", "")
            if aid and aid not in resp_txt:
                errors.append(f"Action ID '{aid}' missing from closure response Markdown.")

    return errors, man_gids, hashes, ps_sec


def main():
    ap = argparse.ArgumentParser(description="Validate Analog Layout Agent Review deliverables.")
    ap.add_argument("--manifest", required=True, help="Path to *_agent_review_manifest.json")
    ap.add_argument("--report", required=True, help="Path to *_agent_review_report.md")
    ap.add_argument("--response", default=None, help="Optional path to review closure response .md")
    ap.add_argument("--pex-report", default=None, help="Optional path to raw Calibre *.pex.report")
    ap.add_argument("--expected-gids", type=int, default=None, help="Expected total GID count")
    ap.add_argument("--expected-cases", type=int, default=None, help="Expected post-sim case count")
    args = ap.parse_args()

    errors, man_gids, hashes, ps_sec = validate_deliverables(
        manifest_path=args.manifest,
        report_path=args.report,
        response_path=args.response,
        pex_report_path=args.pex_report,
        expected_gids=args.expected_gids,
        expected_cases=args.expected_cases,
    )

    if errors:
        print("VALIDATION FAILED:")
        for e in errors:
            print("  -", e)
        sys.exit(1)

    print("ALL REVIEW DELIVERABLE CHECKS PASSED!")
    if man_gids is not None:
        n_noref = sum(1 for g in man_gids if g.get("is_noref"))
        print(f"  - PEX GIDs: {len(man_gids)} total ({len(man_gids) - n_noref} named + {n_noref} <noref>)")
    print(f"  - Artifact SHA-256 verified: {len(hashes)} files (incl. .pex & .pxi)")
    if ps_sec:
        print(f"  - Post-sim cases: {ps_sec.get('total_cases_run')} cases, all_zero_errors={ps_sec.get('all_zero_errors')}, 0 nulls")
    print("  - Forbidden unconditional phrases in report: 0")


if __name__ == "__main__":
    main()
