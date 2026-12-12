#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
"""Apply or self-test PAL 1080p 100p presets on an A7 IV (FW 6.02).

  hq10   12-bit HQ readout, AVC High 4:2:2 10-bit (ae0c8pal_v1 + hd100pal422_v2)
  10bit  stock readout,     AVC High 4:2:2 10-bit (hd100pal422_v2)
  hq8    12-bit HQ readout, AVC High 4:2:0 8-bit  (ae0c8pal_v1)
  stock  stock readout,     AVC High 4:2:0 8-bit  (restore stock)

Camera: PAL, Movie, XAVC S HD 100p 100M, Proxy OFF.
Each preset applies both steps in one USB session; a battery pull or `stock` returns to stock.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CT6 = HERE.parent
if str(CT6) not in sys.path:
    sys.path.insert(0, str(CT6))

import open_gate_apply as kit  # noqa: E402

SENSOR, ENCODER = "ae0c8pal_v1", "hd100pal422_v2"
PRESETS = {
    "hq10": (True, True),
    "10bit": (False, True),
    "hq8": (True, False),
    "stock": (False, False),
}


def build_plan(R, name):
    hq, ten = PRESETS[name]
    s, e = (5 if hq else 6), (19 if ten else 20)
    return [
        (s, SENSOR, R.DESIGN_LIBS[SENSOR][s][1], "level56", "12-bit HQ readout" if hq else "stock readout"),
        (e, ENCODER, R.DESIGN_LIBS[ENCODER][e][1], "level1920", "4:2:2 10-bit" if ten else "4:2:0 8-bit"),
    ]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("preset", choices=list(PRESETS))
    ap.add_argument("--selftest", action="store_true", help="offline checks and simulated session only")
    ap.add_argument("--go", action="store_true", help="run on the connected A7 IV (FW 6.02, PAL)")
    args = ap.parse_args()
    if args.selftest == args.go:
        ap.error("pass --selftest or --go")

    c, R, OS = kit.one_session_modules()
    plan = build_plan(R, args.preset)
    kit.check_libraries(plan)
    ad = OS.DesignAdapter(R, c, name="pal100p_" + args.preset)
    libs = OS.libraries(plan, ad)

    if args.selftest:
        good, bad = OS.selftest(plan, libs, ad)
        print(f"selftest pal100p {args.preset}: {len(good)} passed, {len(bad)} failed")
        for item in bad:
            print("  FAIL:", item)
        return 1 if bad else 0

    print("PAL / Movie / XAVC S HD / 100p 100M / Proxy OFF. Keep power connected.")
    kit.one_session_apply(plan, "6.02", "PAL", kit.last_result_sha())
    print("DONE:", args.preset, "-", ", ".join(s[4] for s in plan))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
