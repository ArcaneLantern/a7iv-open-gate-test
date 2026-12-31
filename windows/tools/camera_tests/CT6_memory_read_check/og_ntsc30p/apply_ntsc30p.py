#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
"""Apply, undo, or self-test NTSC 29.97p open-gate presets on an A7 IV (FW 6.02).

Memory-only; --undo or a battery pull returns the camera to stock.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CT6 = HERE.parent
if str(CT6) not in sys.path:
    sys.path.insert(0, str(CT6))

import ct6_level1_run as R  # noqa: E402
import one_session as OS  # noqa: E402

PRESETS = {
    "3840x2560": ("ogsq880ntsc_v1", "outsz2560_v1", "ogfile2560_hs_s_30_v1"),
    "4992x3328": ("og4992n880ntsc_v1", "og4992cp_v1", "ogfile4992_30_v1"),
    "5248x3456": ("og5248n880ntsc_v1", "og5248cp_v1", "ogfile5248_30_v1"),
    "5376x3520": ("og5376x3520n880ntsc_v1", "og5376x3520cp_v1", "ogfile5376x3520_30_v1"),
}


def make_step(level: int, design: str, fkey: str, what: str):
    _, sha = R.DESIGN_LIBS[design][level]
    return (level, design, sha, fkey, what)


def build_plan(size: str, undo: bool, no_lcd: bool):
    sensor, scaler, encoder = PRESETS[size]
    if undo:
        plan = []
        if not no_lcd:
            plan += [
                make_step(20, "lcdcycle_v7", "level1920", "undo lcdcycle_v7"),
                make_step(17, "lcdfill_v2", "level1617", "undo lcdfill_v2"),
            ]
        plan += [
            make_step(20, encoder, "level1920", f"undo {size} 30p encoder"),
            make_step(17, scaler, "level1617", f"undo {size} scaler"),
            make_step(6, sensor, "level56", f"undo {size} NTSC 0x880 sensor"),
            make_step(14, "dmmwb4688_v1", "level1314", "undo dmmwb4688"),
        ]
        return plan

    plan = [
        make_step(13, "dmmwb4688_v1", "level1314", "raw write buffer (4688 rows)"),
        make_step(5, sensor, "level56", f"sensor {size} NTSC 0x880"),
        make_step(16, scaler, "level1617", f"scaler {size}"),
        make_step(19, encoder, "level1920", f"encoder {size} 29.97p"),
    ]
    if not no_lcd:
        plan += [
            make_step(16, "lcdfill_v2", "level1617", "rear screen 3:2 with focus frames"),
            make_step(19, "lcdcycle_v7", "level1920", "C3 desqueeze cycle"),
        ]
    return plan


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--size", choices=sorted(PRESETS), default="4992x3328",
                    help="NTSC 29.97p open-gate size (default: 4992x3328)")
    ap.add_argument("--undo", action="store_true", help="put back stock bytes in one session")
    ap.add_argument("--no-lcd", action="store_true", help="skip rear-screen 3:2 and C3 cycle steps")
    ap.add_argument("--selftest", action="store_true", help="run offline checks and simulated session only")
    ap.add_argument("--go", action="store_true", help="run on the connected A7 IV (FW 6.02)")
    args = ap.parse_args()
    if args.selftest == args.go:
        ap.error("pass --selftest or --go")

    plan = build_plan(args.size, undo=args.undo, no_lcd=args.no_lcd)
    tag = f"ntsc30p_{args.size}_{'undo' if args.undo else 'apply'}"
    ad = OS.DesignAdapter(R, R.c, name=tag)
    libs = {ad.key(s): ad.prepare(s) for s in plan}

    if args.selftest:
        for step in plan:
            ad.prepare(step)
            ad.offline_checks(step, libs[ad.key(step)])
        good, bad = OS.selftest(plan, libs, ad)
        print(f"selftest {tag}: {len(good)} passed, {len(bad)} failed")
        for item in bad:
            print("  FAIL:", item)
        return 1 if bad else 0

    res = OS.run_live(plan, libs, ad, "6.02")
    if res.get("one_session_stop"):
        print("STOP:", res["one_session_stop"])
        return 1
    print("DONE:", res.get("folder"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
