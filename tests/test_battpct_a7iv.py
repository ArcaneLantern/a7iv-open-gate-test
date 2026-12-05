"""Offline Unicorn and lifecycle tests for battpct_a7iv_v1 (A7 IV 6.02).

Offline-emulated only -- NOT yet run on physical hardware.
"""
import importlib.util
import json
import os
import re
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

DESIGN = ROOT / "windows/tools/modding/designs/battpct_a7iv_v1.json"
CONTRIB_DESIGN = ROOT / "contrib/a7iv/battpct/battpct_a7iv_v1.json"
HEADER = ROOT / "contrib/a7iv/battpct/expected_pb_battpct_a7iv_v1.h"
HAS_UNICORN = importlib.util.find_spec("unicorn") is not None

CTN_USING = (
    0x1BAE3DC,
    0x1BAE450,
    bytes.fromhex(
        "c0035fd6fd7bbda9fd030091f35301a9b3830091f40300aae00313aa7ce34c94ff65359400004039"
        "c0010034740a35940000403960010035408c8052a3c30091a2a30091a1930091a02700b9e0998052"
        "60cc1fb8a02b00b9e00314aa2f9aff97e00313aaa1e24c9420008052f35341a9fd7bc3a8"
    ),
)
START_A = (
    0x21087F4,
    0x2108860,
    bytes.fromhex(
        "e0031baa7c7a3794fffc1f941c0040397c010034e00313aa777a379472a11f941c004039a0bf40b9"
        "1c001c2ae00313aa9c0300529c1f0053a6793794e0031baaa4793794dc000034428c8052e00314aa"
        "216a805211f6ff97cbffff17a0878052e932ec971fb8347181010054"
    ),
)
START_B = (
    0x2108CB0,
    0x2108D10,
    bytes.fromhex(
        "75feff174d793794d0fb1f941b0040391b010034e00313aa4879379443a01f941b004039e00313aa"
        "7b0300527a783794baa30391e0031aaa77783794db0000349f070071428c805221daff54416a8052"
        "63feff17a0878052bc31ec971fb83471"
    ),
)
PCT_USING = (
    0x241A21C,
    0x241A2D4,
    bytes.fromhex(
        "1f0400713f3c00b9f40303aae1040054607841b9e0030035605841b975804639204800b9614a40b9"
        "826a40b9e003212a5f080071007c1f5300009f1a3f000071603201390100805280a2423960360139"
        "e0c79f1aa002002a800000355793d0971f000071e1179f1a802240b9613a01391f04007121020054"
        "817a41b93f000071410080520000811a603200b9130000141f0c0071a10000540000801215008052"
        "204800b9e0ffff17800240b995224139604a00b9dcffff17"
    ),
)
PCT_TOTAL = (
    0x241A740,
    0x241A7A0,
    bytes.fromhex(
        "800240b9816a40b90000010b604a00b980008052603200b9802241396000003580c2423940000034"
        "7f4200b9614a40b9000080523f0000710d010054802241398004003581c24239810000351292d097"
        "1f000071e0179f1a603a013980f240b9"
    ),
)


def _emulate_caution_using(design: dict, patched: bool) -> list[int]:
    from unicorn import UC_ARCH_ARM64, UC_HOOK_CODE, UC_MODE_ARM, Uc
    from unicorn.arm64_const import UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X30

    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base, sz in ((0x1B94000, 0x2000), (0x1BAE000, 0x1000), (0x28F0000, 0x1000), (0x2907000, 0x1000), (0x2EE6000, 0x2000), (0x7000000, 0x10000)):
        mu.mem_map(base, sz)

    code = bytearray(CTN_USING[2])
    if patched:
        p = next(x for x in design["patches"] if x["id"] == "CTN-using")
        rel = int(p["file_off"], 16) - CTN_USING[0]
        code[rel:rel + 4] = bytes.fromhex(p["new"])
    mu.mem_write(CTN_USING[0], bytes(code))

    ret_insn = b"\xc0\x03\x5f\xd6"
    for addr in (0x1B94CF4, 0x1BAE450, 0x28F0DD8, 0x2907BF8, 0x2EE6EC4, 0x2EE71E8):
        mu.mem_write(addr, ret_insn)
    ng_ptr, acc_ptr = 0x7001000, 0x7001010
    mu.mem_write(ng_ptr, b"\x01")
    mu.mem_write(acc_ptr, b"\x00")
    done = 0x7002000
    mu.mem_write(done, ret_insn)
    dialogs: list[int] = []

    def on_code(uc, addr, _sz, _ud):
        if addr == 0x2907BF8:
            uc.reg_write(UC_ARM64_REG_X0, ng_ptr)
        elif addr == 0x28F0DD8:
            uc.reg_write(UC_ARM64_REG_X0, acc_ptr)
        elif addr == 0x1B94CF4:
            x1 = uc.reg_read(UC_ARM64_REG_X1)
            dialogs.append(struct.unpack("<I", uc.mem_read(x1, 4))[0])
        elif addr == done:
            uc.emu_stop()

    mu.hook_add(UC_HOOK_CODE, on_code)
    mu.reg_write(UC_ARM64_REG_SP, 0x700E000)
    mu.reg_write(UC_ARM64_REG_X0, 0x7003000)
    mu.reg_write(UC_ARM64_REG_X30, done)
    mu.emu_start(0x1BAE3E0, done + 4, count=200)
    return dialogs


def _emulate_startup_caution(design: dict, which: str, patched: bool) -> bool:
    from unicorn import UC_ARCH_ARM64, UC_HOOK_CODE, UC_MODE_ARM, Uc
    from unicorn.arm64_const import UC_ARM64_REG_SP, UC_ARM64_REG_W28, UC_ARM64_REG_X0, UC_ARM64_REG_X19, UC_ARM64_REG_X20, UC_ARM64_REG_X29

    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base, sz in ((0x1C15000, 0x1000), (0x2106000, 0x4000), (0x28F0000, 0x1000), (0x2907000, 0x1000), (0x2EE6000, 0x2000), (0x7000000, 0x10000)):
        mu.mem_map(base, sz)

    slice_info = START_A if which == "A" else START_B
    pid = "CTN-start-A" if which == "A" else "CTN-start-B"
    code = bytearray(slice_info[2])
    if patched:
        p = next(x for x in design["patches"] if x["id"] == pid)
        rel = int(p["file_off"], 16) - slice_info[0]
        code[rel:rel + 4] = bytes.fromhex(p["new"])
    mu.mem_write(slice_info[0], bytes(code))

    ret_insn = b"\xc0\x03\x5f\xd6"
    for addr in (0x1C153F8, 0x210608C, 0x210868C, 0x210883C if which == "B" else 0x2108778, 0x28F0DD8, 0x2907BF8, 0x2EE6EC4, 0x2EE71E8):
        mu.mem_write(addr, ret_insn)
    ng_ptr, acc_ptr = 0x7001000, 0x7001010
    mu.mem_write(ng_ptr, b"\x01")
    mu.mem_write(acc_ptr, b"\x00")
    triggered = [False]

    def on_code(uc, addr, _sz, _ud):
        if addr == 0x2907BF8:
            uc.reg_write(UC_ARM64_REG_X0, ng_ptr)
        elif addr == 0x28F0DD8:
            uc.reg_write(UC_ARM64_REG_X0, acc_ptr)
        elif addr == 0x1C153F8:
            uc.reg_write(UC_ARM64_REG_X0, 0)
        elif addr in (0x210608C, 0x210868C) or (which == "B" and addr == 0x210883C):
            triggered[0] = True
            uc.emu_stop()
        elif addr in (0x2108858, 0x2108D0C):
            uc.emu_stop()

    mu.hook_add(UC_HOOK_CODE, on_code)
    mu.reg_write(UC_ARM64_REG_SP, 0x700D000)
    mu.reg_write(UC_ARM64_REG_X29, 0x700D100)
    mu.mem_write(0x700D100 + 0xBC, struct.pack("<I", 0))
    mu.reg_write(UC_ARM64_REG_X19, 0x7004000)
    mu.reg_write(UC_ARM64_REG_X20, 0x7005000)
    mu.reg_write(UC_ARM64_REG_W28, 0 if which == "A" else 1)
    start_pc = slice_info[0] if which == "A" else 0x2108CB4
    mu.emu_start(start_pc, slice_info[1], count=200)
    return triggered[0]


def _emulate_percentage_using(design: dict, patched: bool) -> tuple[int, int]:
    from unicorn import UC_ARCH_ARM64, UC_HOOK_CODE, UC_MODE_ARM, Uc
    from unicorn.arm64_const import UC_ARM64_REG_SP, UC_ARM64_REG_W0, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X19, UC_ARM64_REG_X3

    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base, sz in ((0x183E000, 0x1000), (0x241A000, 0x1000), (0x7000000, 0x10000)):
        mu.mem_map(base, sz)

    code = bytearray(PCT_USING[2])
    if patched:
        for pid in ("PCT-using-1", "PCT-using-2"):
            p = next(x for x in design["patches"] if x["id"] == pid)
            rel = int(p["file_off"], 16) - PCT_USING[0]
            code[rel:rel + 4] = bytes.fromhex(p["new"])
    mu.mem_write(PCT_USING[0], bytes(code))
    mu.mem_write(0x183EFD4, b"\xc0\x03\x5f\xd6")
    mu.mem_write(0x241A2F4, b"\xc0\x03\x5f\xd6")

    out_obj, in_obj = 0x7002000, 0x7003000
    mu.mem_write(in_obj + 0x178, struct.pack("<I", 0))
    mu.mem_write(in_obj + 0x158, struct.pack("<I", 75))
    mu.mem_write(in_obj + 0x1A0, b"\x01")
    mu.mem_write(in_obj + 0x68, struct.pack("<I", 2))
    mu.mem_write(in_obj + 0x20, struct.pack("<I", 1))

    def on_code(uc, addr, _sz, _ud):
        if addr == 0x183EFD4:
            uc.reg_write(UC_ARM64_REG_W0, 0)
        elif addr == 0x241A2F4:
            uc.emu_stop()

    mu.hook_add(UC_HOOK_CODE, on_code)
    mu.reg_write(UC_ARM64_REG_SP, 0x700E000)
    mu.reg_write(UC_ARM64_REG_X19, out_obj)
    mu.reg_write(UC_ARM64_REG_X0, 1)
    mu.reg_write(UC_ARM64_REG_X1, out_obj)
    mu.reg_write(UC_ARM64_REG_X3, in_obj)
    mu.emu_start(PCT_USING[0], 0x241A2F8, count=200)
    return struct.unpack("<i", mu.mem_read(out_obj + 0x48, 4))[0], mu.mem_read(out_obj + 0x4E, 1)[0]


def _emulate_percentage_total(design: dict, patched: bool) -> int:
    from unicorn import UC_ARCH_ARM64, UC_HOOK_CODE, UC_MODE_ARM, Uc
    from unicorn.arm64_const import UC_ARM64_REG_SP, UC_ARM64_REG_W0, UC_ARM64_REG_X19, UC_ARM64_REG_X20

    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for base, sz in ((0x183E000, 0x1000), (0x241A000, 0x1000), (0x7000000, 0x10000)):
        mu.mem_map(base, sz)

    code = bytearray(PCT_TOTAL[2])
    if patched:
        for pid in ("PCT-tot-1", "PCT-tot-2", "PCT-tot-3", "PCT-tot-4"):
            p = next(x for x in design["patches"] if x["id"] == pid)
            rel = int(p["file_off"], 16) - PCT_TOTAL[0]
            code[rel:rel + 4] = bytes.fromhex(p["new"])
    mu.mem_write(PCT_TOTAL[0], bytes(code))
    mu.mem_write(0x183EFD4, b"\xc0\x03\x5f\xd6")
    mu.mem_write(0x241A810, bytes.fromhex("00008052e1ffff17"))  # mov w0, #0; b #0x241a798
    mu.mem_write(0x241A79C, b"\xc0\x03\x5f\xd6")

    out_obj, in_obj = 0x7002000, 0x7003000
    mu.mem_write(in_obj + 0x0, struct.pack("<I", 75))
    mu.mem_write(in_obj + 0x68, struct.pack("<I", 0))
    mu.mem_write(in_obj + 0x48, b"\x01")
    mu.mem_write(in_obj + 0xB0, b"\x01")

    def on_code(uc, addr, _sz, _ud):
        if addr == 0x183EFD4:
            uc.reg_write(UC_ARM64_REG_W0, 0)
        elif addr == 0x241A79C:
            uc.emu_stop()

    mu.hook_add(UC_HOOK_CODE, on_code)
    mu.reg_write(UC_ARM64_REG_SP, 0x700E000)
    mu.reg_write(UC_ARM64_REG_X19, out_obj)
    mu.reg_write(UC_ARM64_REG_X20, in_obj)
    mu.emu_start(PCT_TOTAL[0], PCT_TOTAL[1], count=200)
    return mu.mem_read(out_obj + 0x4E, 1)[0]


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
        if nr == 56:  # openat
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
        elif nr == 57:  # close
            fds.pop(x0 & 0xFFFFFFFF, None)
            uc.reg_write(A.UC_ARM64_REG_X0, 0)
        elif nr == 63:  # read
            ent = fds.get(x0 & 0xFFFFFFFF)
            data = maps_bytes if ent and ent[0] == "maps" else (b"im.elf\x00" if ent and ent[0] == "comm" else b"")
            pos = ent[1] if ent else 0
            chunk = data[pos:pos + x2]
            if chunk:
                uc.mem_write(x1, chunk)
                ent[1] = pos + len(chunk)
            uc.reg_write(A.UC_ARM64_REG_X0, len(chunk))
        elif nr == 64:  # write
            chunk = bytes(uc.mem_read(x1, x2))
            out.extend(chunk)
            uc.reg_write(A.UC_ARM64_REG_X0, len(chunk))
        elif nr == 67:  # pread64
            off = x3 - AP_BASE
            assert 0 <= off and off + x2 <= len(appfw_mem), f"OOB pread {x3:#x}"
            uc.mem_write(x1, bytes(appfw_mem[off:off + x2]))
            uc.reg_write(A.UC_ARM64_REG_X0, x2)
        elif nr == 68:  # pwrite64
            off = x3 - AP_BASE
            assert 0 <= off and off + x2 <= len(appfw_mem), f"OOB pwrite {x3:#x}"
            appfw_mem[off:off + x2] = bytes(uc.mem_read(x1, x2))
            uc.reg_write(A.UC_ARM64_REG_X0, x2)
        elif nr == 175:  # geteuid
            uc.reg_write(A.UC_ARM64_REG_X0, 0)
        else:
            uc.reg_write(A.UC_ARM64_REG_X0, (-38) & 0xFFFFFFFFFFFFFFFF)

    mu.hook_add(UC_HOOK_INTR, on_svc)
    for fn in inits:
        mu.reg_write(A.UC_ARM64_REG_SP, 0x21080000)
        mu.reg_write(A.UC_ARM64_REG_X30, STOP_ADDR)
        mu.emu_start(fn, STOP_ADDR, count=500000)
    return out.decode("utf8", errors="replace"), mem_flags


class BattPctA7IVTests(unittest.TestCase):
    def test_libraries_present_and_pinned(self):
        self.assertIn("battpct_a7iv_v1", R.DESIGN_LIBS)
        pins = R.DESIGN_LIBS["battpct_a7iv_v1"]
        for lvl, step in ((36, app.BATT_PCT_CHECK), (37, app.BATT_PCT_APPLY), (38, app.BATT_PCT_PUTBACK)):
            name, sha = pins[lvl]
            self.assertEqual(step[0], lvl)
            self.assertEqual(step[1], "battpct_a7iv_v1")
            self.assertEqual(step[2], sha)
            self.assertEqual(c.sha256((CT6 / "helper" / name).read_bytes()), sha, f"level {lvl}")

    def test_design_json_and_header_match(self):
        self.assertEqual(DESIGN.read_text(encoding="utf8"), CONTRIB_DESIGN.read_text(encoding="utf8"))
        d = json.loads(DESIGN.read_text(encoding="utf8"))
        self.assertEqual(d["design"], "battpct_a7iv_v1")
        self.assertEqual(d["build"], "a7iv_602")
        self.assertEqual(d["persistent_writes"], False)
        self.assertEqual(len(d["patches"]), 16)
        self.assertEqual(len(d["guards"]), 13)
        hdr = HEADER.read_text(encoding="utf8")
        self.assertIn('#define PB_DESIGN "battpct_a7iv_v1"', hdr)
        self.assertIn('#define PB_LIB "appFw.so"', hdr)
        self.assertIn("#define PB_N_S0 29", hdr)

    def test_ct6_result_parser_and_judge(self):
        ad = osn.DesignAdapter(R, c)
        prev_level, prev_design = R.LEVEL, R.DESIGN
        try:
            R.LEVEL, R.DESIGN = 36, "battpct_a7iv_v1"
            body = (
                b"readcheck 1 level 36\neuid 0\n"
                b"== level 36: check (read-only) the sites of battpct_a7iv_v1 in appFw.so\n"
                b"appFw.so mapped at 0x10000000-0x150c0000 r-xp\n"
                b"== level 36 verdict: READY: stock\n"
                b"== done, bytes written before this line: "
            )
            facts = R.check_result(body + b"%d\n" % len(body))
            self.assertTrue(facts["header_ok"] and facts["complete"])
            ok, txt, hard = ad.judge(app.BATT_PCT_CHECK, facts)
            self.assertTrue(ok and not hard and "READY" in txt)
        finally:
            R.LEVEL, R.DESIGN = prev_level, prev_design

    def test_launchers_desktop_and_cli_selftest_dry_run(self):
        for name in ("batt_pct_apply", "batt_pct_putback"):
            self.assertTrue((ROOT / "macos" / f"{name}.command").is_file())
            self.assertTrue((ROOT / "windows" / f"{name}.cmd").is_file())
        d = json.loads((ROOT / "desktop/kit_options.json").read_text(encoding="utf8"))
        action_args = [tuple(a["args"]) for a in d["actions"]]
        for flag in ("--battpct-check", "--battpct-only", "--battpct-putback"):
            self.assertIn((flag,), action_args)
        self.assertIn(("--batt-pct",), [tuple(b["args"]) for b in d["boxes"]])
        for args in (["--battpct-check"], ["--battpct-only"], ["--battpct-putback"], ["--batt-pct"]):
            for mode in ("--selftest", "--dry-run"):
                r = subprocess.run(
                    [sys.executable, "-I", "-B", str(CT6 / "open_gate_apply.py"), *args, mode],
                    capture_output=True, text=True, encoding="utf8", errors="replace",
                )
                self.assertEqual(r.returncode, 0, (args, mode, r.stdout[-400:], r.stderr[-400:]))

    @unittest.skipUnless(HAS_UNICORN, "unicorn not installed")
    def test_unicorn_appfw_slices_and_elf_lifecycle(self):
        design = json.loads(DESIGN.read_text(encoding="utf8"))
        # 1. Stock vs patched behavior on real A7 IV 6.02 appFw.so slices
        self.assertEqual(_emulate_caution_using(design, False), [0x462])
        self.assertEqual(_emulate_caution_using(design, True), [])
        self.assertTrue(_emulate_startup_caution(design, "A", False))
        self.assertFalse(_emulate_startup_caution(design, "A", True))
        self.assertTrue(_emulate_startup_caution(design, "B", False))
        self.assertFalse(_emulate_startup_caution(design, "B", True))
        self.assertEqual(_emulate_percentage_using(design, False), (75, 0))
        self.assertEqual(_emulate_percentage_using(design, True), (75, 1))
        self.assertEqual(_emulate_percentage_total(design, False), 0)
        self.assertEqual(_emulate_percentage_total(design, True), 1)

        # 2. Full AArch64 ELF constructor execution on simulated /proc/self/mem (sparse or real appFw.so)
        appfw_env = os.environ.get("A7IV_APPFW")
        if appfw_env and Path(appfw_env).is_file():
            buf = bytearray(Path(appfw_env).read_bytes()[:0x50C0000])
        else:
            buf = bytearray(0x2500000)
            for g in design["guards"]:
                off = int(g["file_off"], 16)
                b = bytes.fromhex(g["expected"])
                buf[off:off + len(b)] = b
            for p in design["patches"]:
                off = int(p["file_off"], 16)
                b = bytes.fromhex(p["old"])
                buf[off:off + len(b)] = b
        stock_snapshot = bytes(buf)

        libs = {lvl: CT6 / "helper" / R.DESIGN_LIBS["battpct_a7iv_v1"][lvl][0] for lvl in (36, 37, 38)}
        out36, f36 = _emulate_pb_elf(libs[36], buf)
        self.assertEqual(f36, [0])
        self.assertIn("== level 36 verdict: READY:", out36)
        self.assertEqual(bytes(buf), stock_snapshot)

        out37, f37 = _emulate_pb_elf(libs[37], buf)
        self.assertEqual(f37, [2])
        self.assertIn("DONE: every site holds the target bytes (apply)", out37)
        for p in design["patches"]:
            off = int(p["file_off"], 16)
            self.assertEqual(bytes(buf[off:off + 4]).hex(), p["new"])

        out36a, _ = _emulate_pb_elf(libs[36], buf)
        self.assertIn("== level 36 verdict: APPLIED:", out36a)

        out38, _ = _emulate_pb_elf(libs[38], buf)
        self.assertIn("DONE: every site holds the target bytes (put back)", out38)
        self.assertEqual(bytes(buf), stock_snapshot)

        # 3. 1-bit guard tamper refuses cleanly with zero writes
        g_off = int(design["guards"][1]["file_off"], 16)
        buf[g_off] ^= 1
        out_bad, _ = _emulate_pb_elf(libs[37], buf)
        self.assertIn("!! ", out_bad)
        self.assertNotIn("DONE:", out_bad)
        for p in design["patches"]:
            off = int(p["file_off"], 16)
            self.assertEqual(bytes(buf[off:off + 4]).hex(), p["old"])
