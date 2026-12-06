"""Offline ARM32 Thumb-2 + AArch64 DMA ELF Unicorn tests for ibisroll_a7iv_v1 (A7 IV 6.02).

Offline-emulated only -- NOT yet run on physical hardware.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import struct
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CT6 = ROOT / "windows/tools/camera_tests/CT6_memory_read_check"
sys.path.insert(0, str(CT6))
sys.path.insert(0, str(CT6.parent / "CT1_usb_first_contact"))
import ct1_common as c  # noqa: E402
import ct6_level1_run as R  # noqa: E402
import open_gate_apply as app  # noqa: E402

DESIGN = ROOT / "windows/tools/modding/designs/ibisroll_a7iv_v1.json"
CONTRIB_DESIGN = ROOT / "contrib/a7iv/ibisroll/ibisroll_a7iv_v1.json"
HEADER = ROOT / "contrib/a7iv/ibisroll/expected_words_ibisroll_a7iv_v1.h"
HAS_UNICORN = importlib.util.find_spec("unicorn") is not None

CP_BASE = 0x108000


def _load_cp_mem(design: dict) -> bytearray:
    cp_env = os.environ.get("A7IV_CPAPP_B")
    if cp_env and Path(cp_env).is_file():
        return bytearray(Path(cp_env).read_bytes())
    buf = bytearray(0xA00000)
    for g in design["guards"]:
        off = int(g["ram_address"], 16) - CP_BASE
        b = bytes.fromhex(g["bytes"])
        buf[off:off + len(b)] = b
    for s in design["sites"]:
        off = int(s["ram_address"], 16) - CP_BASE
        b = bytes.fromhex(s["old"])
        buf[off:off + 4] = b
    return buf


def _emulate_dma_elf(so_path: Path, ram: bytearray, fail_readback_after: int | None = None) -> tuple[str, list[tuple[int, list[int]]], int]:
    from unicorn import UC_ARCH_ARM64, UC_HOOK_CODE, UC_HOOK_INTR, UC_MODE_ARM, Uc
    from unicorn import arm64_const as A

    elf = so_path.read_bytes()
    off, es, num = struct.unpack_from("<Q", elf, 0x20)[0], *struct.unpack_from("<HH", elf, 0x36)
    ph = [struct.unpack_from("<IIQQQQQQ", elf, off + k * es) for k in range(num)]
    SOB, STUB, BUF, PHYS, STACK, STOP = 0x10000000, 0x20000000, 0x30000000, 0x410000000, 0x40000000, 0x50000000
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.reg_write(A.UC_ARM64_REG_CPACR_EL1, mu.reg_read(A.UC_ARM64_REG_CPACR_EL1) | (3 << 20))
    for base, size in ((SOB, 0x100000), (STUB, 0x1000), (BUF, 0x2000), (STACK, 0x100000), (STOP, 0x1000)):
        mu.mem_map(base, size)
    for p in ph:
        if p[0] == 1:
            mu.mem_write(SOB + p[3], elf[p[2]:p[2] + p[5]])
    va2off = lambda va: next(p[2] + va - p[3] for p in ph if p[0] == 1 and p[3] <= va < p[3] + p[5])
    dyn = next(p for p in ph if p[0] == 2)
    tags = {}
    for o in range(dyn[2], dyn[2] + dyn[5], 16):
        t, v = struct.unpack_from("<qQ", elf, o)
        if t == 0:
            break
        if t != 1:
            tags[t] = v
    cstr = lambda o: elf[o:elf.index(b"\0", o)].decode()
    name = lambda i: cstr(va2off(tags[5]) + struct.unpack_from("<I", elf, va2off(tags[6]) + 24 * i)[0])
    stubs = {"_Z9dmm_allocjPj": STUB, "_Z8dmm_freej": STUB + 16, "sen_dma_transfer": STUB + 32}
    for a in stubs.values():
        mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
    for t, s in ((7, 8), (23, 2)):
        for o in range(va2off(tags[t]), va2off(tags[t]) + tags[s], 24) if t in tags else ():
            where, info, add = struct.unpack_from("<QQq", elf, o)
            val = SOB + add if info & 0xFFFFFFFF == 1027 else stubs[name(info >> 32)]
            mu.mem_write(SOB + where, struct.pack("<Q", val))
    init = [struct.unpack("<Q", mu.mem_read(SOB + tags[25] + o, 8))[0] for o in range(0, tags[27], 8)]

    st = {"out": bytearray(), "writes": [], "alloc": 0, "n_writes": 0, "corrupt_next": False, "fds": {}}
    X = lambda n: getattr(A, f"UC_ARM64_REG_X{n}")

    def hook_code(uc, addr, _sz, _):
        if addr == STUB:
            uc.mem_write(uc.reg_read(X(1)), struct.pack("<I", 0x42))
            uc.reg_write(X(0), PHYS)
            st["alloc"] += 1
        elif addr == STUB + 16:
            assert uc.reg_read(X(0)) == 0x42
            uc.reg_write(X(0), 0)
            st["alloc"] -= 1
        elif addr == STUB + 32:
            d, src, dst, n = (uc.reg_read(X(i)) for i in range(4))
            if d == 0:
                assert dst == PHYS and src >= CP_BASE and src + n <= CP_BASE + len(ram)
                data = bytearray(ram[src - CP_BASE:src - CP_BASE + n])
                if st["corrupt_next"]:
                    for i in range(len(data)):
                        data[i] ^= 0x55
                    st["corrupt_next"] = False
                uc.mem_write(BUF, bytes(data))
            elif d == 1:
                assert src == PHYS and n == 64 and (dst & 63) == 0
                old_line = bytes(ram[dst - CP_BASE:dst - CP_BASE + 64])
                new_line = bytes(uc.mem_read(BUF, 64))
                diffs = [i for i in range(64) if old_line[i] != new_line[i]]
                ram[dst - CP_BASE:dst - CP_BASE + 64] = new_line
                st["writes"].append((dst, diffs))
                st["n_writes"] += 1
                if fail_readback_after is not None and st["n_writes"] == fail_readback_after:
                    st["corrupt_next"] = True
            else:
                raise AssertionError(f"bad DMA direction {d}")
            uc.reg_write(X(0), 0)

    def hook_svc(uc, _i, _):
        nr, a0, a1, a2, a3, a4, a5 = (uc.reg_read(X(i)) for i in (8, 0, 1, 2, 3, 4, 5))
        if nr == 56:
            raw = uc.mem_read(a1, 128)
            path = raw[:raw.index(0)].decode()
            if path == "/dev/mem":
                r = 4
            elif path.endswith("readcheck_result.txt"):
                r = 3
            elif path.startswith("/proc/"):
                r = 5
                st["fds"][5] = [b"im.elf\x00", 0]
            else:
                r = -2
        elif nr == 63:
            if a0 in st["fds"]:
                buf, pos = st["fds"][a0]
                chunk = buf[pos:pos + a2]
                if chunk:
                    uc.mem_write(a1, chunk)
                st["fds"][a0][1] = pos + len(chunk)
                r = len(chunk)
            else:
                r = 0
        elif nr == 64:
            if a0 == 3:
                st["out"].extend(uc.mem_read(a1, a2))
            r = a2
        elif nr == 222:
            assert a4 == 4 and a5 == PHYS
            r = BUF
        elif nr in (57, 61, 78, 160, 215, 172, 173, 174, 175, 176, 177):
            r = 0 if nr != 172 else 100
        else:
            r = -38
        uc.reg_write(X(0), r & ((1 << 64) - 1))

    mu.hook_add(UC_HOOK_CODE, hook_code)
    mu.hook_add(UC_HOOK_INTR, hook_svc)
    for fn in init:
        mu.reg_write(A.UC_ARM64_REG_SP, STACK + 0x80000)
        mu.reg_write(A.UC_ARM64_REG_X30, STOP)
        mu.emu_start(fn, STOP)
    return bytes(st["out"]).decode("utf8", errors="replace"), st["writes"], st["alloc"]


def _emulate_thumb_roll_behavior(cp_bytes: bytearray) -> dict:
    from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_THUMB, Uc
    from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R4, UC_ARM_REG_R6, UC_ARM_REG_R10, UC_ARM_REG_R11, UC_ARM_REG_R5, UC_ARM_REG_SP

    mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    mu.mem_map(0x00100000, 0xA00000)  # cpapp-b.bin code + consts
    mu.mem_map(0x01400000, 0x100000)  # coprocessor data globals (0x0140b138, 0x014ae640, 0x014f4251)
    mu.mem_map(0x02000000, 0x10000)   # stack + caller scratch

    mu.mem_write(CP_BASE, bytes(cp_bytes[:0x9F0000]))
    ret_thumb = bytes.fromhex("7047")  # bx lr
    for fn in (0x9BBBA2, 0x9B604A, 0x9B5FF6, 0x9A01E4):
        mu.mem_write(fn, ret_thumb)

    # Set sentinel globals
    mu.mem_write(0x014AE642, struct.pack("<HHh", 0x1234, 0x5678, -321))
    mu.mem_write(0x0140B138, struct.pack("<IIII", 11, 22, 33, 44))
    mu.mem_write(0x0140B570, struct.pack("<I", 0x0140B800))
    mu.mem_write(0x0140B800, struct.pack("<HH", 0, 0x777))
    mu.mem_write(0x014F4251, b"\x00\x01\x01")
    mu.mem_write(0x0140D900, struct.pack("<I", 0x02003000))

    stop = 0x02008000
    mu.mem_write(stop, ret_thumb)
    seen_calls: list[str] = []

    def on_code(uc, addr, _sz, _ud):
        if addr == 0x9BBBA2:
            uc.reg_write(UC_ARM_REG_R0, 0)  # stock normally runs Roll filter when 0
        elif addr == 0x9B604A:
            seen_calls.append("roll_filter_active")
            uc.emu_stop()
        elif addr == 0x9A01E4:
            seen_calls.append("pitch_yaw_active")
        elif addr == stop:
            uc.emu_stop()

    hk = mu.hook_add(UC_HOOK_CODE, on_code)
    try:
        # 1. Test Roll getters first with sentinel Roll globals
        xy_out = 0x02001000
        mu.reg_write(UC_ARM_REG_SP, 0x0200E000)
        mu.reg_write(UC_ARM_REG_LR, stop | 1)
        mu.reg_write(UC_ARM_REG_R0, xy_out)
        mu.reg_write(UC_ARM_REG_R1, xy_out + 4)
        mu.emu_start(0x9B5F9C | 1, stop, count=64)
        gx = struct.unpack("<H", mu.mem_read(xy_out, 2))[0]
        gy = struct.unpack("<H", mu.mem_read(xy_out + 4, 2))[0]

        mu.reg_write(UC_ARM_REG_SP, 0x0200E000)
        mu.reg_write(UC_ARM_REG_LR, stop | 1)
        mu.emu_start(0x9B5FB6 | 1, stop, count=64)
        ang1 = struct.unpack("<i", struct.pack("<I", mu.reg_read(UC_ARM_REG_R0)))[0]

        mu.reg_write(UC_ARM_REG_SP, 0x0200E000)
        mu.reg_write(UC_ARM_REG_LR, stop | 1)
        mu.emu_start(0x9B5FC4 | 1, stop, count=64)
        ang2 = struct.unpack("<i", struct.pack("<I", mu.reg_read(UC_ARM_REG_R0)))[0]

        # 2. Test Pitch/Yaw + Roll dispatcher snippet 0x9b97c4..0x9b9816
        ctx = 0x02002000
        mu.mem_write(ctx + 4, struct.pack("<I", 5))    # Pitch/Yaw mode == 5
        mu.mem_write(ctx + 0x10, struct.pack("<I", 0)) # Do not invoke Roll yet
        mu.reg_write(UC_ARM_REG_SP, 0x0200E000)
        mu.reg_write(UC_ARM_REG_R4, ctx)
        mu.reg_write(UC_ARM_REG_R5, 0)
        mu.reg_write(UC_ARM_REG_R6, 0)
        mu.reg_write(UC_ARM_REG_R10, 0)
        mu.reg_write(UC_ARM_REG_R11, 0)
        mu.emu_start(0x9B97C4 | 1, 0x9B9816, count=64)

        # 3. Test Roll IBIS filter 0x9b54a2 directly
        mu.reg_write(UC_ARM_REG_SP, 0x0200E000)
        mu.reg_write(UC_ARM_REG_LR, stop | 1)
        mu.reg_write(UC_ARM_REG_R0, 0x02003000)
        mu.reg_write(UC_ARM_REG_R1, 0)
        mu.emu_start(0x9B54A2 | 1, stop, count=200)

        roll_x_after, roll_y_after, roll_ang_after = struct.unpack("<HHh", mu.mem_read(0x014AE642, 6))
        reset_flag = mu.mem_read(0x014F4251, 1)[0]
        return {
            "getters": (gx, gy, ang1, ang2),
            "seen": seen_calls,
            "roll_x_after": roll_x_after,
            "roll_y_after": roll_y_after,
            "roll_ang_after": roll_ang_after,
            "reset_flag": reset_flag,
        }
    finally:
        mu.hook_del(hk)


class IbisRollA7IVTests(unittest.TestCase):
    def test_libraries_present_and_pinned(self):
        self.assertIn("ibisroll_a7iv_v1", R.DESIGN_LIBS)
        pins = R.DESIGN_LIBS["ibisroll_a7iv_v1"]
        for lvl, step in ((16, app.IBIS_ROLL_LOCK), (17, app.IBIS_ROLL_LOCK_PB)):
            name, sha = pins[lvl]
            self.assertEqual(step[0], lvl)
            self.assertEqual(step[1], "ibisroll_a7iv_v1")
            self.assertEqual(step[2], sha)
            self.assertEqual(c.sha256((CT6 / "helper" / name).read_bytes()), sha, f"level {lvl}")

    def test_design_json_cachelines_and_ddxbase_disjoint(self):
        self.assertEqual(DESIGN.read_text(encoding="utf8"), CONTRIB_DESIGN.read_text(encoding="utf8"))
        d = json.loads(DESIGN.read_text(encoding="utf8"))
        self.assertEqual(d["design"], "ibisroll_a7iv_v1")
        self.assertEqual(d["build"], "a7iv_602")
        self.assertEqual(len(d["sites"]), 5)
        self.assertEqual(len(d["guards"]), 8)
        for s in d["sites"]:
            va = int(s["ram_address"], 16)
            self.assertEqual(va % 4, 0)
            self.assertLessEqual(va & 63, 60)
            self.assertNotIn(va, (0x7D9EA4, 0xB10F40))
        for g in d["guards"]:
            va = int(g["ram_address"], 16)
            ln = int(g["len"])
            self.assertLessEqual((va & 63) + ln, 64)
        hdr = HEADER.read_text(encoding="utf8")
        self.assertIn('#define WORDS_DESIGN "ibisroll_a7iv_v1"', hdr)

    def test_launchers_desktop_and_cli_selftest_dry_run(self):
        for name in ("ibis_roll_lock_apply", "ibis_roll_lock_putback"):
            self.assertTrue((ROOT / "macos" / f"{name}.command").is_file())
            self.assertTrue((ROOT / "windows" / f"{name}.cmd").is_file())
        d = json.loads((ROOT / "desktop/kit_options.json").read_text(encoding="utf8"))
        action_args = [tuple(a["args"]) for a in d["actions"]]
        for flag in ("--ibis-roll-lock-only", "--ibis-roll-lock-putback"):
            self.assertIn((flag,), action_args)
        self.assertIn(("--ibis-roll-lock",), [tuple(b["args"]) for b in d["boxes"]])
        for args in (["--ibis-roll-lock-only"], ["--ibis-roll-lock-putback"], ["--ibis-roll-lock"]):
            for mode in ("--selftest", "--dry-run"):
                r = subprocess.run(
                    [sys.executable, "-I", "-B", str(CT6 / "open_gate_apply.py"), *args, mode],
                    capture_output=True, text=True, encoding="utf8", errors="replace",
                )
                self.assertEqual(r.returncode, 0, (args, mode, r.stdout[-400:], r.stderr[-400:]))

    @unittest.skipUnless(HAS_UNICORN, "unicorn not installed")
    def test_unicorn_dma_elf_and_thumb2_roll_behavior(self):
        design = json.loads(DESIGN.read_text(encoding="utf8"))
        ram = _load_cp_mem(design)
        stock_snapshot = bytes(ram)
        libs = {lvl: CT6 / "helper" / R.DESIGN_LIBS["ibisroll_a7iv_v1"][lvl][0] for lvl in (16, 17)}

        # 1. Level 16 apply -> 5 writes, memory matches patched state, buffer freed
        out16, w16, alloc16 = _emulate_dma_elf(libs[16], ram)
        self.assertEqual(alloc16, 0)
        self.assertIn("DONE: every site holds the target bytes (apply)", out16)
        self.assertEqual(len(w16), 5)
        for s in design["sites"]:
            off = int(s["ram_address"], 16) - CP_BASE
            self.assertEqual(bytes(ram[off:off + 4]).hex(), s["new"])

        # 2. Real Thumb-2 execution on patched vs stock cpapp-b.bin (when A7IV_CPAPP_B is provided)
        if os.environ.get("A7IV_CPAPP_B") and Path(os.environ["A7IV_CPAPP_B"]).is_file():
            res_stock = _emulate_thumb_roll_behavior(bytearray(stock_snapshot))
            self.assertEqual(res_stock["getters"], (0x1234, 0x5678, -321, -321))
            self.assertIn("pitch_yaw_active", res_stock["seen"])
            self.assertIn("roll_filter_active", res_stock["seen"])
            self.assertEqual(res_stock["roll_ang_after"], -321)

            res_patched = _emulate_thumb_roll_behavior(bytearray(ram))
            self.assertEqual(res_patched["getters"], (0, 0, 0, 0))
            self.assertIn("pitch_yaw_active", res_patched["seen"])
            self.assertNotIn("roll_filter_active", res_patched["seen"])
            self.assertEqual(res_patched["roll_x_after"], 0)
            self.assertEqual(res_patched["roll_ang_after"], 0)
            self.assertEqual(res_patched["reset_flag"], 1)

        # 3. Idempotent apply -> 0 writes
        out16b, w16b, alloc16b = _emulate_dma_elf(libs[16], ram)
        self.assertEqual(alloc16b, 0)
        self.assertIn("NOTHING TO DO:", out16b)
        self.assertEqual(w16b, [])

        # 4. Level 17 putback -> restores exact stock bytes
        out17, w17, alloc17 = _emulate_dma_elf(libs[17], ram)
        self.assertEqual(alloc17, 0)
        self.assertIn("DONE: every site holds the target bytes (put back)", out17)
        self.assertEqual(len(w17), 5)
        self.assertEqual(bytes(ram), stock_snapshot)

        # 5. Mid-apply readback failure rolls back cleanly
        ram_fail = bytearray(stock_snapshot)
        out_rb, _, alloc_rb = _emulate_dma_elf(libs[16], ram_fail, fail_readback_after=3)
        self.assertEqual(alloc_rb, 0)
        self.assertIn("NOT DONE: a step failed; every site this run touched was put back", out_rb)
        self.assertEqual(bytes(ram_fail), stock_snapshot)

        # 6. 1-bit guard tamper refuses with zero writes
        ram_bad = bytearray(stock_snapshot)
        g_off = int(design["guards"][0]["ram_address"], 16) - CP_BASE
        ram_bad[g_off] ^= 1
        out_bad, w_bad, alloc_bad = _emulate_dma_elf(libs[16], ram_bad)
        self.assertEqual(alloc_bad, 0)
        self.assertIn("!! ", out_bad)
        self.assertEqual(w_bad, [])
