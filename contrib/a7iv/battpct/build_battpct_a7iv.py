#!/usr/bin/env python3
"""Generate battpct_a7iv_v1 design JSON, PB_H C header, and libJit_level{36,37,38}_battpct_a7iv_v1.so for A7 IV 6.02.

Unlocks battery percentage display and skips repeated non-InfoLITHIUM caution
popups (#0x462) for third-party / unauthenticated batteries by patching the 12
local NG-dependent percentage suppression checks and 4 accepted-caution reads
in appFw.so PT_LOAD[0] (volatile RAM only, offline-emulated only).

Usage:
  python build_battpct_a7iv.py [--appfw PATH] [--compile]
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
CT6 = ROOT / "windows/tools/camera_tests/CT6_memory_read_check"
HERE = Path(__file__).resolve().parent
DESIGN_OUT = ROOT / "windows/tools/modding/designs/battpct_a7iv_v1.json"
CONTRIB_DESIGN_OUT = HERE / "battpct_a7iv_v1.json"
HEADER_OUT = HERE / "expected_pb_battpct_a7iv_v1.h"

APPFW_SHA256 = "1e1b9202eaa69198f20df03dbfdab2f103b206cc4ebcd2e7bd817e6a710018a2"

# 16 sites in appFw.so PT_LOAD[0] (file offset == virtual address):
# - 12 percentage display sites (translator_battery_using, translator_battery_sub,
#   translator_battery_total_amount): force NG flag read -> mov wN, #0
# - 4 accepted-caution #0x462 read sites (after bl #0x28f0dd8): force -> mov wN, #1
PATCHES = [
    ("PCT-using-1", 0x0241A238, "75804639", "15008052", "translator_battery_using::translate", "percentage_display: ldrb w21, [x3, #0x1a0] -> mov w21, #0"),
    ("PCT-using-2", 0x0241A2C8, "95224139", "15008052", "translator_battery_using::translate", "percentage_display: ldrb w21, [x20, #0x48] -> mov w21, #0"),
    ("PCT-sub-1", 0x0241A488, "75804639", "15008052", "translator_battery_sub::translate", "percentage_display: ldrb w21, [x3, #0x1a0] -> mov w21, #0"),
    ("PCT-sub-2", 0x0241A4F4, "75204139", "15008052", "translator_battery_sub::translate", "percentage_display: ldrb w21, [x3, #0x48] -> mov w21, #0"),
    ("PCT-tot-1", 0x0241A758, "80224139", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0x48] -> mov w0, #0"),
    ("PCT-tot-2", 0x0241A760, "80c24239", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0xb0] -> mov w0, #0"),
    ("PCT-tot-3", 0x0241A77C, "80224139", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0x48] -> mov w0, #0"),
    ("PCT-tot-4", 0x0241A784, "81c24239", "01008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w1, [x20, #0xb0] -> mov w1, #0"),
    ("PCT-tot-5", 0x0241A7E0, "80224139", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0x48] -> mov w0, #0"),
    ("PCT-tot-6", 0x0241A844, "80224139", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0x48] -> mov w0, #0"),
    ("PCT-tot-7", 0x0241A940, "80224139", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0x48] -> mov w0, #0"),
    ("PCT-tot-8", 0x0241A950, "80c24239", "00008052", "translator_battery_total_amount::translate", "percentage_display: ldrb w0, [x20, #0xb0] -> mov w0, #0"),
    ("CTN-using", 0x01BAE40C, "00004039", "20008052", "0x1bae3e0", "using battery caution #0x462: ldrb w0, [x0] -> mov w0, #1"),
    ("CTN-sub", 0x01BAE480, "00004039", "20008052", "0x1bae454", "secondary battery caution #0x462: ldrb w0, [x0] -> mov w0, #1"),
    ("CTN-start-A", 0x02108814, "1c004039", "3c008052", "0x21087f4", "startup caution #0x462 path A: ldrb w28, [x0] -> mov w28, #1"),
    ("CTN-start-B", 0x02108CD0, "1b004039", "3b008052", "0x2108cb0", "startup caution #0x462 path B: ldrb w27, [x0] -> mov w27, #1"),
]

# Verification guards in appFw.so PT_LOAD[0] (strictly non-overlapping with PATCHES):
GUARDS = [
    (0x0000000, 16, bytes.fromhex("7f454c46020101030000000000000000"), "ELF64 header magic"),
    (0x1BAE3FC, 16, bytes.fromhex("ff65359400004039c0010034740a3594"), "using battery caution #0x462 pre-site guard"),
    (0x1BAE470, 16, bytes.fromhex("ec65359400004039c0010034570a3594"), "secondary battery caution #0x462 pre-site guard"),
    (0x2108804, 16, bytes.fromhex("7c010034e00313aa777a379472a11f94"), "startup caution #0x462 path A pre-site guard"),
    (0x2108CC0, 16, bytes.fromhex("1b010034e00313aa4879379443a01f94"), "startup caution #0x462 path B pre-site guard"),
    (0x241A228, 16, bytes.fromhex("e1040054607841b9e0030035605841b9"), "translator_battery_using pre-site guard"),
    (0x241A2B4, 16, bytes.fromhex("0000801215008052204800b9e0ffff17"), "translator_battery_using branch guard"),
    (0x241A478, 16, bytes.fromhex("3f3c00b9f40303aa81030054605841b9"), "translator_battery_sub pre-site guard"),
    (0x241A4E0, 16, bytes.fromhex("1f040071e1000054400080521b000014"), "translator_battery_sub branch guard"),
    (0x241A748, 16, bytes.fromhex("0000010b604a00b980008052603200b9"), "translator_battery_total_amount pre-site guard"),
    (0x241A7E8, 16, bytes.fromhex("3f0c007121ffff54808a40b91f040071"), "translator_battery_total_amount mid-site guard 1"),
    (0x241A830, 16, bytes.fromhex("00486138610000102088208b00001fd6"), "translator_battery_total_amount mid-site guard 2"),
    (0x241A930, 16, bytes.fromhex("7f320139b491d0971f04007140010054"), "translator_battery_total_amount tail guard"),
]


def verify_layout_and_binary(appfw_path: Path | None) -> None:
    covered = set()
    for _, off, old_hex, new_hex, _, _ in PATCHES:
        assert len(old_hex) == 8 and len(new_hex) == 8 and old_hex != new_hex
        for b in range(off, off + 4):
            assert b not in covered, f"overlapping patch at 0x{b:x}"
            covered.add(b)
    for off, length, expected, note in GUARDS:
        assert len(expected) == length and 1 <= length <= 16, note
        for b in range(off, off + length):
            assert b not in covered, f"guard {note} overlaps patch at 0x{b:x}"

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
    for pid, off, old_hex, _, _, _ in PATCHES:
        actual = raw[off:off + 4].hex()
        if actual != old_hex:
            raise SystemExit(f"Site {pid} mismatch at 0x{off:x}: got {actual}, expected {old_hex}")


def fmt_c_bytes(data: bytes) -> str:
    padded = list(data) + [0] * (16 - len(data))
    return "{ " + ", ".join(f"0x{b:02x}" for b in padded) + " }"


def write_outputs() -> None:
    design = {
        "schema_version": 1,
        "design": "battpct_a7iv_v1",
        "build": "a7iv_602",
        "camera": "ILCE-7M4 (A7 IV), firmware 6.02",
        "title": "Battery percentage + skip non-InfoLITHIUM #0x462 caution popup for third-party batteries (volatile RAM)",
        "status": "offline-emulated only, not yet run on physical hardware",
        "target_library": "appFw.so",
        "persistent_writes": False,
        "artifact_sha256": {
            "appFw.so": APPFW_SHA256,
        },
        "patches": [
            {
                "id": pid,
                "binary": "appFw.so",
                "kind": "PB-s0",
                "function": fn,
                "file_off": f"0x{off:x}",
                "va": f"0x{off:x}",
                "old": old_hex,
                "new": new_hex,
                "code": True,
                "note": note,
            }
            for pid, off, old_hex, new_hex, fn, note in PATCHES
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

    s0_entries = []
    for off, length, expected, note in GUARDS:
        s0_entries.append(
            f"    {{ 0x{off:x}, {length}, 0, {fmt_c_bytes(expected)}, {{ 0 }} }}, /* guard: {note} */"
        )
    for pid, off, old_hex, new_hex, _, _ in PATCHES:
        old_b = bytes.fromhex(old_hex)
        new_b = bytes.fromhex(new_hex)
        s0_entries.append(
            f"    {{ 0x{off:x}, {len(old_b)}, 1, {fmt_c_bytes(old_b)}, {fmt_c_bytes(new_b)} }}, /* {pid} */"
        )

    header = "\n".join([
        "/* Generated by contrib/a7iv/battpct/build_battpct_a7iv.py. Do not edit. */",
        f"/* appFw.so {APPFW_SHA256[:16]}... (ILCE-7M4 / A7 IV, firmware 6.02). */",
        '#define PB_DESIGN "battpct_a7iv_v1"',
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
        out_so = CT6 / "helper" / f"libJit_level{lvl}_battpct_a7iv_v1.so"
        subprocess.run(
            base_flags + [
                f"-DLEVEL={lvl}",
                '-DPB_H="expected_pb_battpct_a7iv_v1.h"',
                "-I", str(HERE),
                str(readcheck_c),
                "-o", str(out_so),
            ],
            check=True,
        )
        sha = hashlib.sha256(out_so.read_bytes()).hexdigest()
        print(f"{sha} {out_so.stat().st_size} {out_so.name}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Build battpct_a7iv_v1 design JSON, PB_H header, and .so helpers.")
    ap.add_argument("--appfw", type=Path, default=None, help="Optional unpacked A7 IV 6.02 appFw.so path for verification")
    ap.add_argument("--readcheck", type=Path, default=None, help="Path to readcheck.c when compiling .so helpers")
    ap.add_argument("--compile", action="store_true", help="Compile libJit_level{36,37,38}_battpct_a7iv_v1.so using ziglang")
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
