"""Offline Unicorn and lifecycle tests for brightmag_a7iv_v1 (A7 IV 6.02).

Offline-emulated only -- NOT yet run on physical hardware.
"""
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
import one_session as osn  # noqa: E402
import open_gate_apply as app  # noqa: E402

DESIGN = ROOT / "windows/tools/modding/designs/brightmag_a7iv_v1.json"
CONTRIB_DESIGN = ROOT / "contrib/a7iv/brightmag/brightmag_a7iv_v1.json"
HEADER = ROOT / "contrib/a7iv/brightmag/expected_pb_brightmag_a7iv_v1.h"
HAS_UNICORN = importlib.util.find_spec("unicorn") is not None

GETTER_VA = 0x183F6C4
CALLER_VA = 0x1BA1540
MAGNIFY_FN = 0x1BA08DC
BRIGHT_CHK_FN = 0x192E3C8
BRIGHT_STATE_FN = 0x1B8C4AC
LOCK_FN = 0x2EE71E8
UNLOCK_FN = 0x2EE6EC4
RET_EXIT = 0x1BA14D8
MODEL_IDX_ADDR = 0x5A59788
EXCLUSION_VA = 0x37BB3E0

GETTER_BYTES = bytes.fromhex("c01002d0018887b9e0fb009000e00d91007861b8c0035fd6")
CALLER_BYTES = bytes.fromhex(
    "6178f29780000035e00314aae4fcff97e2ffff17e00315aa9c33f6971f1c007240ffff54"
    "e00313aa20174d94d0abff97150040b9e00313aa53164d94bf0a0071c0faff54f1ffff17"
)


def _emulate_caller_aarch64(table_word: int, bright_active: int, bright_state: int = 2) -> list[str]:
    from unicorn import UC_ARCH_ARM64, UC_HOOK_CODE, UC_MODE_ARM, Uc
    from unicorn.arm64_const import UC_ARM64_REG_SP, UC_ARM64_REG_W0, UC_ARM64_REG_X0, UC_ARM64_REG_X19, UC_ARM64_REG_X20, UC_ARM64_REG_X21, UC_ARM64_REG_X30

    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base, size in (
        (0x183F000, 0x1000),
        (0x192E000, 0x1000),
        (0x1B8C000, 0x1000),
        (0x1BA0000, 0x2000),
        (0x2EE6000, 0x2000),
        (0x37BB000, 0x1000),
        (0x5A59000, 0x1000),
        (0x7000000, 0x10000),
    ):
        mu.mem_map(base, size)

    mu.mem_write(GETTER_VA, GETTER_BYTES)
    mu.mem_write(CALLER_VA, CALLER_BYTES)
    ret_insn = b"\xc0\x03\x5f\xd6"
    for fn in (MAGNIFY_FN, BRIGHT_CHK_FN, BRIGHT_STATE_FN, LOCK_FN, UNLOCK_FN, RET_EXIT):
        mu.mem_write(fn, ret_insn)

    mu.mem_write(MODEL_IDX_ADDR, struct.pack("<I", 26))  # PRODUCT_MODEL_SA index 26 (PRODUCT_MODEL_SL)
    mu.mem_write(EXCLUSION_VA, struct.pack("<I", table_word))
    state_ptr = 0x7002000
    mu.mem_write(state_ptr, struct.pack("<I", bright_state))

    seen: list[str] = []

    def on_code(uc, addr, _sz, _ud):
        if addr == BRIGHT_CHK_FN:
            seen.append("bright_chk")
            uc.reg_write(UC_ARM64_REG_W0, bright_active)
        elif addr == BRIGHT_STATE_FN:
            uc.reg_write(UC_ARM64_REG_X0, state_ptr)
        elif addr == MAGNIFY_FN:
            seen.append("magnify")
        elif addr == RET_EXIT:
            seen.append("done_ok" if "magnify" in seen else "done_blocked")
            uc.emu_stop()

    mu.hook_add(UC_HOOK_CODE, on_code)
    mu.reg_write(UC_ARM64_REG_SP, 0x700E000)
    mu.reg_write(UC_ARM64_REG_X19, 0x7003000)
    mu.reg_write(UC_ARM64_REG_X20, 0x1111)
    mu.reg_write(UC_ARM64_REG_X21, 0x2222)
    mu.reg_write(UC_ARM64_REG_X30, RET_EXIT)
    mu.emu_start(CALLER_VA, RET_EXIT + 4, count=128)
    return seen


def _emulate_pb_elf(so_path: Path, appfw_mem: bytearray) -> tuple[str, list[int]]:
    from elftools.elf.elffile import ELFFile
    from unicorn import UC_ARCH_ARM64, UC_HOOK_INTR, UC_MODE_ARM, Uc
    from unicorn import arm64_const as A

    AP_BASE, AP_END = 0x10000000, 0x150C0000
    ELF_BASE = 0x20000000
    STOP_ADDR = 0x22000000
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.reg_write(A.UC_ARM64_REG_CPACR_EL1, mu.reg_read(A.UC_ARM64_REG_CPACR_EL1) | (3 << 20))
    mu.mem_map(ELF_BASE, 0x40000)
    mu.mem_map(0x21000000, 0x100000)
    mu.mem_map(STOP_ADDR, 0x1000)

    raw = so_path.read_bytes()
    with so_path.open("rb") as f:
        elf = ELFFile(f)
        for seg in elf.iter_segments():
            if seg["p_type"] == "PT_LOAD":
                mu.mem_write(ELF_BASE + seg["p_vaddr"], raw[seg["p_offset"]:seg["p_offset"] + seg["p_filesz"]])
        rela = elf.get_section_by_name(".rela.dyn")
        if rela:
            for r in rela.iter_relocations():
                if r["r_info_type"] == 1027:
                    mu.mem_write(ELF_BASE + r["r_offset"], struct.pack("<Q", ELF_BASE + r["r_addend"]))
        ia_sec = elf.get_section_by_name(".init_array")
        ia = mu.mem_read(ELF_BASE + ia_sec["sh_addr"], ia_sec["sh_size"])
        inits = [struct.unpack_from("<Q", ia, i)[0] for i in range(0, len(ia), 8) if struct.unpack_from("<Q", ia, i)[0]]

    maps_bytes = f"{AP_BASE:x}-{AP_END:x} r-xp 00000000 00:00 1 /usr/lib/appFw.so\n".encode("ascii")
    fds = {}
    nxt = [10]
    out = bytearray()
    mem_flags: list[int] = []

    def cstr(p):
        b = bytearray()
        while len(b) < 256:
            ch = mu.mem_read(p + len(b), 1)[0]
            if ch == 0:
                break
            b.append(ch)
        return b.decode("utf8", errors="replace")

    def on_svc(uc, _i, _ud):
        nr = uc.reg_read(A.UC_ARM64_REG_X8)
        x0, x1, x2, x3 = [uc.reg_read(getattr(A, f"UC_ARM64_REG_X{k}")) for k in range(4)]
        if nr == 56:
            path = cstr(x1)
            fd = nxt[0]
            nxt[0] += 1
            if path.endswith("readcheck_result.txt"):
                fds[fd] = ["out", 0]
            elif path == "/proc/self/maps":
                fds[fd] = ["maps", 0]
            elif path == "/proc/self/mem":
                mem_flags.append(x2 & 0xFFFFFFFF)
                fds[fd] = ["mem", 0]
            elif path == "/proc/self/comm":
                fds[fd] = ["comm", 0]
            else:
                uc.reg_write(A.UC_ARM64_REG_X0, (-2) & 0xFFFFFFFFFFFFFFFF)
                return
            uc.reg_write(A.UC_ARM64_REG_X0, fd)
        elif nr == 57:
            fds.pop(x0 & 0xFFFFFFFF, None)
            uc.reg_write(A.UC_ARM64_REG_X0, 0)
        elif nr == 63:
            ent = fds.get(x0 & 0xFFFFFFFF)
            data = maps_bytes if ent and ent[0] == "maps" else (b"im.elf\x00" if ent and ent[0] == "comm" else b"")
            pos = ent[1] if ent else 0
            chunk = data[pos:pos + x2]
            if chunk:
                uc.mem_write(x1, chunk)
                ent[1] = pos + len(chunk)
            uc.reg_write(A.UC_ARM64_REG_X0, len(chunk))
        elif nr == 64:
            chunk = bytes(uc.mem_read(x1, x2))
            out.extend(chunk)
            uc.reg_write(A.UC_ARM64_REG_X0, len(chunk))
        elif nr == 67:
            off = x3 - AP_BASE
            assert 0 <= off and off + x2 <= len(appfw_mem)
            uc.mem_write(x1, bytes(appfw_mem[off:off + x2]))
            uc.reg_write(A.UC_ARM64_REG_X0, x2)
        elif nr == 68:
            off = x3 - AP_BASE
            assert 0 <= off and off + x2 <= len(appfw_mem)
            appfw_mem[off:off + x2] = bytes(uc.mem_read(x1, x2))
            uc.reg_write(A.UC_ARM64_REG_X0, x2)
        elif nr == 175:
            uc.reg_write(A.UC_ARM64_REG_X0, 0)
        else:
            uc.reg_write(A.UC_ARM64_REG_X0, (-38) & 0xFFFFFFFFFFFFFFFF)

    mu.hook_add(UC_HOOK_INTR, on_svc)
    for fn in inits:
        mu.reg_write(A.UC_ARM64_REG_SP, 0x21080000)
        mu.reg_write(A.UC_ARM64_REG_X30, STOP_ADDR)
        mu.emu_start(fn, STOP_ADDR, count=500000)
    return out.decode("utf8", errors="replace"), mem_flags


class BrightMagA7IVTests(unittest.TestCase):
    def test_libraries_present_and_pinned(self):
        self.assertIn("brightmag_a7iv_v1", R.DESIGN_LIBS)
        pins = R.DESIGN_LIBS["brightmag_a7iv_v1"]
        for lvl, step in ((36, app.BRIGHT_MAG_CHECK), (37, app.BRIGHT_MAG_APPLY), (38, app.BRIGHT_MAG_PUTBACK)):
            name, sha = pins[lvl]
            self.assertEqual(step[0], lvl)
            self.assertEqual(step[1], "brightmag_a7iv_v1")
            self.assertEqual(step[2], sha)
            self.assertEqual(c.sha256((CT6 / "helper" / name).read_bytes()), sha, f"level {lvl}")

    def test_design_json_and_header_match(self):
        self.assertEqual(DESIGN.read_text(encoding="utf8"), CONTRIB_DESIGN.read_text(encoding="utf8"))
        d = json.loads(DESIGN.read_text(encoding="utf8"))
        self.assertEqual(d["design"], "brightmag_a7iv_v1")
        self.assertEqual(d["build"], "a7iv_602")
        self.assertEqual(len(d["patches"]), 1)
        self.assertEqual(len(d["guards"]), 5)
        hdr = HEADER.read_text(encoding="utf8")
        self.assertIn('#define PB_DESIGN "brightmag_a7iv_v1"', hdr)
        self.assertIn("#define PB_N_S0 6", hdr)

    def test_launchers_desktop_and_cli_selftest_dry_run(self):
        for name in ("bright_mag_apply", "bright_mag_putback"):
            self.assertTrue((ROOT / "macos" / f"{name}.command").is_file())
            self.assertTrue((ROOT / "windows" / f"{name}.cmd").is_file())
        d = json.loads((ROOT / "desktop/kit_options.json").read_text(encoding="utf8"))
        action_args = [tuple(a["args"]) for a in d["actions"]]
        for flag in ("--brightmag-check", "--brightmag-only", "--brightmag-putback"):
            self.assertIn((flag,), action_args)
        self.assertIn(("--bright-mag",), [tuple(b["args"]) for b in d["boxes"]])
        for args in (["--brightmag-check"], ["--brightmag-only"], ["--brightmag-putback"], ["--bright-mag"]):
            for mode in ("--selftest", "--dry-run"):
                r = subprocess.run(
                    [sys.executable, "-I", "-B", str(CT6 / "open_gate_apply.py"), *args, mode],
                    capture_output=True, text=True, encoding="utf8", errors="replace",
                )
                self.assertEqual(r.returncode, 0, (args, mode, r.stdout[-400:], r.stderr[-400:]))

    @unittest.skipUnless(HAS_UNICORN, "unicorn not installed")
    def test_unicorn_caller_and_elf_lifecycle(self):
        # Stock tbl[26]=1 + Bright Monitoring active (1, state=2) -> blocked
        self.assertEqual(_emulate_caller_aarch64(1, 1, 2), ["bright_chk", "done_blocked"])
        # Stock tbl[26]=1 + Bright Monitoring off (0) -> magnify runs
        self.assertEqual(_emulate_caller_aarch64(1, 0, 2), ["bright_chk", "magnify", "done_ok"])
        # Patched tbl[26]=0 + Bright Monitoring active -> Focus Magnifier unlocked!
        self.assertEqual(_emulate_caller_aarch64(0, 1, 2), ["magnify", "done_ok"])

        design = json.loads(DESIGN.read_text(encoding="utf8"))
        appfw_env = os.environ.get("A7IV_APPFW")
        if appfw_env and Path(appfw_env).is_file():
            buf = bytearray(Path(appfw_env).read_bytes()[:0x50C0000])
        else:
            buf = bytearray(0x37C0000)
            for g in design["guards"]:
                off = int(g["file_off"], 16)
                b = bytes.fromhex(g["expected"])
                buf[off:off + len(b)] = b
            for p in design["patches"]:
                off = int(p["file_off"], 16)
                b = bytes.fromhex(p["old"])
                buf[off:off + len(b)] = b
        stock_snapshot = bytes(buf)

        libs = {lvl: CT6 / "helper" / R.DESIGN_LIBS["brightmag_a7iv_v1"][lvl][0] for lvl in (36, 37, 38)}
        out36, f36 = _emulate_pb_elf(libs[36], buf)
        self.assertEqual(f36, [0])
        self.assertIn("== level 36 verdict: READY:", out36)
        self.assertEqual(bytes(buf), stock_snapshot)

        out37, f37 = _emulate_pb_elf(libs[37], buf)
        self.assertEqual(f37, [2])
        self.assertIn("DONE: every site holds the target bytes (apply)", out37)
        self.assertEqual(bytes(buf[EXCLUSION_VA:EXCLUSION_VA + 4]).hex(), "00000000")

        out36a, _ = _emulate_pb_elf(libs[36], buf)
        self.assertIn("== level 36 verdict: APPLIED:", out36a)

        out38, _ = _emulate_pb_elf(libs[38], buf)
        self.assertIn("DONE: every site holds the target bytes (put back)", out38)
        self.assertEqual(bytes(buf), stock_snapshot)

        # 1-bit guard tamper refuses cleanly
        g_off = int(design["guards"][1]["file_off"], 16)
        buf[g_off] ^= 1
        out_bad, _ = _emulate_pb_elf(libs[37], buf)
        self.assertIn("!! ", out_bad)
        self.assertNotIn("DONE:", out_bad)
        self.assertEqual(bytes(buf[EXCLUSION_VA:EXCLUSION_VA + 4]).hex(), "01000000")
