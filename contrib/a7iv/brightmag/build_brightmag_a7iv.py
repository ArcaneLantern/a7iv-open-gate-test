#!/usr/bin/env python3
"""Generate brightmag_a7iv_v1 design JSON, PB_H C header, and libJit_level{36,37,38}_brightmag_a7iv_v1.so for A7 IV 6.02.

Unlocks Focus Magnifier during Bright Monitoring by clearing the static
feature_manager exclusion entry (PRODUCT_MODEL_SA index 26 = PRODUCT_MODEL_SL)
in appFw.so PT_LOAD[0] (volatile RAM only, offline-emulated only).

Usage:
  python build_brightmag_a7iv.py [--appfw PATH] [--readcheck PATH] [--compile]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
CT6 = ROOT / "windows/tools/camera_tests/CT6_memory_read_check"
DESIGN_OUT = ROOT / "windows/tools/modding/designs/brightmag_a7iv_v1.json"
CONTRIB_DESIGN_OUT = HERE / "brightmag_a7iv_v1.json"
HEADER_OUT = HERE / "expected_pb_brightmag_a7iv_v1.h"

APPFW_SHA256 = "1e1b9202eaa69198f20df03dbfdab2f103b206cc4ebcd2e7bd817e6a710018a2"

# On A7 IV 6.02: 0x29504f8 returns raw model code 0 (PRODUCT_MODEL_SL);
# 0x183ecc0 maps raw 0 -> PRODUCT_MODEL_SA index 26 (0x1a) in [0x5a59788];
# getter 0x183f6c4 returns ((uint32_t *)0x37bb378)[26] at 0x37bb3e0 (stock 1 -> 0).
PATCH_OFF = 0x37BB3E0
OLD_BYTES = bytes.fromhex("01000000")
NEW_BYTES = bytes.fromhex("00000000")

GUARDS = [
    (0x0000000, 16, bytes.fromhex("7f454c46020101030000000000000000"), "ELF64 header magic"),
    (0x183F6C4, 16, bytes.fromhex("c01002d0018887b9e0fb009000e00d91"), "exclusive_focus_mag_during_bright_monitoring getter"),
    (0x1BA1540, 16, bytes.fromhex("6178f29780000035e00314aae4fcff97"), "Focus Magnifier caller decision sequence"),
    (0x37BB3D0, 16, bytes.fromhex("00000000010000000100000001000000"), "pre-site 16B rodata guard"),
    (0x37BB3E4, 16, bytes.fromhex("00000000010000000100000000000000"), "post-site 16B rodata guard"),
]


def verify_layout_and_binary(appfw_path: Path | None) -> None:
    site_range = set(range(PATCH_OFF, PATCH_OFF + len(OLD_BYTES)))
    for off, length, expected, note in GUARDS:
        assert len(expected) == length and 1 <= length <= 16, note
        assert not (site_range & set(range(off, off + length))), f"guard overlaps site: {note}"

    if appfw_path is None:
        return
    raw = appfw_path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != APPFW_SHA256:
        raise SystemExit(f"appFw.so SHA-256 mismatch: got {sha}, expected {APPFW_SHA256}")
    for off, length, expected, note in GUARDS:
        actual = raw[off:off + length]
        if actual != expected:
            raise SystemExit(f"Guard mismatch at 0x{off:x} ({note}): got {actual.hex()}, expected {expected.hex()}")
    actual_site = raw[PATCH_OFF:PATCH_OFF + len(OLD_BYTES)]
    if actual_site != OLD_BYTES:
        raise SystemExit(f"Site mismatch at 0x{PATCH_OFF:x}: got {actual_site.hex()}, expected {OLD_BYTES.hex()}")


def fmt_c_bytes(data: bytes) -> str:
    padded = list(data) + [0] * (16 - len(data))
    return "{ " + ", ".join(f"0x{b:02x}" for b in padded) + " }"


def write_outputs() -> None:
    design = {
        "schema_version": 1,
        "design": "brightmag_a7iv_v1",
        "build": "a7iv_602",
        "camera": "ILCE-7M4 (A7 IV), firmware 6.02",
        "title": "Unlock Focus Magnifier during Bright Monitoring (volatile RAM)",
        "status": "offline-emulated only, not yet run on physical hardware",
        "target_library": "appFw.so",
        "persistent_writes": False,
        "artifact_sha256": {
            "appFw.so": APPFW_SHA256,
        },
        "patches": [
            {
                "id": "FM-bright-mag",
                "binary": "appFw.so",
                "kind": "FM-rodata",
                "function": "feature_manager::exclusive_focus_mag_during_bright_monitoring",
                "file_off": f"0x{PATCH_OFF:x}",
                "va": f"0x{PATCH_OFF:x}",
                "old": OLD_BYTES.hex(),
                "new": NEW_BYTES.hex(),
                "code": False,
                "note": "Clear Bright Monitoring Focus Magnifier exclusion entry for PRODUCT_MODEL_SA index 26 (PRODUCT_MODEL_SL): 1 -> 0",
            }
        ],
        "guards": [
            {
                "binary": "appFw.so",
                "file_off": f"0x{off:x}",
                "va": f"0x{off:x}",
                "len": length,
                "expected": expected.hex(),
                "note": note,
            }
            for off, length, expected, note in GUARDS
        ],
    }
    txt = json.dumps(design, indent=1) + "\n"
    DESIGN_OUT.write_text(txt, encoding="utf8")
    CONTRIB_DESIGN_OUT.write_text(txt, encoding="utf8")

    s0_entries = [
        f"    {{ 0x{off:x}, {length}, 0, {fmt_c_bytes(expected)}, {{ 0 }} }}, /* guard: {note} */"
        for off, length, expected, note in GUARDS
    ]
    s0_entries.append(
        f"    {{ 0x{PATCH_OFF:x}, {len(OLD_BYTES)}, 1, {fmt_c_bytes(OLD_BYTES)}, {fmt_c_bytes(NEW_BYTES)} }}, /* FM-bright-mag */"
    )

    header = "\n".join([
        "/* Generated by contrib/a7iv/brightmag/build_brightmag_a7iv.py. Do not edit. */",
        f"/* appFw.so {APPFW_SHA256[:16]}... (ILCE-7M4 / A7 IV, firmware 6.02). */",
        '#define PB_DESIGN "brightmag_a7iv_v1"',
        '#define PB_LIB "appFw.so"',
        f"#define PB_N_S0 {len(s0_entries)}",
        "#define PB_N_DS 0",
        "#define PB_N_PTR 0",
        "#define PB_N_TREE 0",
        "#define PB_BLOCK_BYTES 0",
        "#define PB_MAX 32",
        "static const struct pb_site pb_s0[PB_N_S0] = {",
        *s0_entries,
        "};",
        "static const struct pb_site pb_ds[1] = { { 0 } };",
        "static const u32 pb_ds_foff[1] = { 0 };",
        "static const struct pb_ptr pb_ptr[1] = { { 0 } };",
        "static const struct pb_treev pb_trees[1] = { { 0 } };",
        "static const u8 pb_block[1] = { 0 };",
        "",
    ])
    HEADER_OUT.write_text(header, encoding="utf8")


def compile_libs(readcheck_c: Path) -> None:
    base_flags = [
        sys.executable, "-m", "ziglang", "cc", "-target", "aarch64-linux-gnu",
        "-std=gnu11", "-O1", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
        "-nostdlib", "-ffreestanding", "-fno-stack-protector", "-fno-builtin",
        "-fno-asynchronous-unwind-tables", "-Wl,-soname,libJit.so",
        "-Wl,--no-undefined", "-Wl,-z,now", "-g0", "-s", "-Wl,-z,max-page-size=4096",
    ]
    for lvl in (36, 37, 38):
        out_so = CT6 / "helper" / f"libJit_level{lvl}_brightmag_a7iv_v1.so"
        subprocess.run(
            base_flags + [
                f"-DLEVEL={lvl}",
                '-DPB_H="expected_pb_brightmag_a7iv_v1.h"',
                "-I", str(HERE),
                str(readcheck_c),
                "-o", str(out_so),
            ],
            check=True,
        )
        sha = hashlib.sha256(out_so.read_bytes()).hexdigest()
        print(f"{sha} {out_so.stat().st_size} {out_so.name}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Build brightmag_a7iv_v1 design JSON, PB_H header, and .so helpers.")
    ap.add_argument("--appfw", type=Path, default=None, help="Optional unpacked A7 IV 6.02 appFw.so path for verification")
    ap.add_argument("--readcheck", type=Path, default=None, help="Path to readcheck.c when compiling .so helpers")
    ap.add_argument("--compile", action="store_true", help="Compile libJit_level{36,37,38}_brightmag_a7iv_v1.so using ziglang")
    args = ap.parse_args()

    appfw_path = args.appfw or (Path(os.environ["A7IV_APPFW"]) if os.environ.get("A7IV_APPFW") else None)
    verify_layout_and_binary(appfw_path)
    write_outputs()
    print(f"Wrote {DESIGN_OUT.relative_to(ROOT)} and {HEADER_OUT.relative_to(ROOT)}")
    if args.compile:
        rc = args.readcheck or (Path(os.environ["A7IV_READCHECK_C"]) if os.environ.get("A7IV_READCHECK_C") else CT6 / "helper/readcheck.c")
        compile_libs(rc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
