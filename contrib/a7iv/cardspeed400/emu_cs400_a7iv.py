"""Self-contained AArch64 Unicorn ELF emulator for cardspeed400_a7iv_v1 (levels 18, 19, 20).

Offline emulation only; executes the real compiled libJit .so constructors against a
simulated A7 IV 6.02 process mapping /libmpr.so (PT_LOAD[0] r-xp + PT_LOAD[1] rw-p)
and optionally executes RateCheck::GetMediaTransferRateInh on the resulting memory state.
"""
from __future__ import annotations

import os
import struct
from pathlib import Path

from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM64, UC_HOOK_INTR, UC_MODE_ARM, Uc
from unicorn import arm64_const as A

PAGE = 0x1000
LIB_BASE = 0x7F60000000
SO_BASE = 0x40000000
STACK_TOP = 0x50080000
STOP_ADDR = 0x60000000
RESULT_PATH = "/tmp_wbshd/readcheck_result.txt"
DATA_DELTA = 0x10000

O_RDONLY = 0
O_WRONLY = 1
O_RDWR = 2

DEFAULT_MAPS = "\n".join([
    f"{LIB_BASE:x}-{LIB_BASE + 0x2ea000:x} r-xp 00000000 fd:00 42 /usr/lib/libmpr.so",
    f"{LIB_BASE + 0x2fa000:x}-{LIB_BASE + 0x373000:x} rw-p 002ea000 fd:00 42 /usr/lib/libmpr.so",
]) + "\n"


def sparse_libmpr_from_design(design: dict) -> bytes:
    """Build a minimal sparse libmpr.so image from design JSON when no firmware file is supplied."""
    img = bytearray(0x373000)
    elf = bytes.fromhex(design["elf_header"]["stock"])
    img[0:len(elf)] = elf
    g_fo = int(design["guard"]["file_off"], 16)
    g_bytes = bytes.fromhex(design["guard"]["stock"])
    img[g_fo:g_fo + len(g_bytes)] = g_bytes
    for dg in design["data_guards"]:
        fo = int(dg["file_off"], 16)
        b = bytes.fromhex(dg["stock"])
        img[fo:fo + len(b)] = b
    return bytes(img)


class MprProcess:
    """Simulated A7 IV process holding multi-segment /usr/lib/libmpr.so mappings."""

    def __init__(self, libmpr: bytes, maps_text: str = DEFAULT_MAPS):
        self.libmpr = libmpr
        self.maps_text = maps_text
        self.regions = []
        for line in maps_text.splitlines():
            if not line.strip():
                continue
            p = line.split(None, 5)
            lo, hi = (int(x, 16) for x in p[0].split("-"))
            self.regions.append([lo, hi, p[1], int(p[2], 16), p[5].strip() if len(p) > 5 else ""])
        base = [r for r in self.regions if r[4].endswith("/libmpr.so") and r[3] == 0]
        assert len(base) == 1
        self.base = base[0][0]
        self.pages: dict[int, bytearray] = {}
        self.written: set[int] = set()

    def clone(self) -> "MprProcess":
        c = MprProcess(self.libmpr, self.maps_text)
        c.pages = {pa: bytearray(d) for pa, d in self.pages.items()}
        c.written = set()
        return c

    def region_of(self, addr: int):
        for r in self.regions:
            if r[0] <= addr < r[1] and r[2] != "---p":
                return r
        return None

    def page(self, pa: int) -> bytearray:
        if pa not in self.pages:
            r = self.region_of(pa)
            data = bytearray(PAGE)
            if r and r[4].endswith("/libmpr.so"):
                fo = r[3] + (pa - r[0])
                chunk = self.libmpr[fo:fo + PAGE]
                data[:len(chunk)] = chunk
            self.pages[pa] = data
        return self.pages[pa]

    def mem_read(self, addr: int, size: int) -> bytes | None:
        out = bytearray()
        cur = addr
        rem = size
        while rem > 0:
            r = self.region_of(cur)
            if not r or r[2][0] != "r":
                return None
            pa = cur & ~(PAGE - 1)
            off = cur - pa
            take = min(rem, PAGE - off)
            out.extend(self.page(pa)[off:off + take])
            cur += take
            rem -= take
        return bytes(out)

    def mem_write(self, addr: int, data: bytes) -> bool:
        cur = addr
        idx = 0
        rem = len(data)
        while rem > 0:
            r = self.region_of(cur)
            if not r:
                return False
            pa = cur & ~(PAGE - 1)
            off = cur - pa
            take = min(rem, PAGE - off)
            pg = self.page(pa)
            pg[off:off + take] = data[idx:idx + take]
            self.written.add(pa)
            cur += take
            idx += take
            rem -= take
        return True


def _load_elf_inits(mu: Uc, so_path: Path) -> list[int]:
    raw = so_path.read_bytes()
    with so_path.open("rb") as f:
        elf = ELFFile(f)
        loads = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
        hi = max(s["p_vaddr"] + s["p_memsz"] for s in loads)
        span = (hi + 0xFFF) & ~0xFFF
        mu.mem_map(SO_BASE, span + 0x10000)
        for s in loads:
            va = s["p_vaddr"]
            off = s["p_offset"]
            fsz = s["p_filesz"]
            mu.mem_write(SO_BASE + va, raw[off:off + fsz])
        rela_dyn = elf.get_section_by_name(".rela.dyn")
        if rela_dyn:
            for r in rela_dyn.iter_relocations():
                if r["r_info_type"] == 1027:  # R_AARCH64_RELATIVE
                    mu.mem_write(SO_BASE + r["r_offset"], struct.pack("<Q", SO_BASE + r["r_addend"]))
        init_arr = elf.get_section_by_name(".init_array")
        if not init_arr:
            return []
        arr_bytes = mu.mem_read(SO_BASE + init_arr["sh_addr"], init_arr["sh_size"])
        return [struct.unpack_from("<Q", arr_bytes, i)[0] for i in range(0, len(arr_bytes), 8)
                if struct.unpack_from("<Q", arr_bytes, i)[0]]


def run_elf(so_path: Path, proc: MprProcess, fail_write_after: int | None = None, existing_result: bytes | None = None) -> dict:
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.reg_write(A.UC_ARM64_REG_CPACR_EL1, mu.reg_read(A.UC_ARM64_REG_CPACR_EL1) | (3 << 20))
    mu.mem_map(0x50000000, 0x100000)
    mu.mem_map(STOP_ADDR, 0x1000)

    inits = _load_elf_inits(mu, so_path)
    assert len(inits) == 1, f"expected 1 init constructor in {so_path}, got {inits}"

    fds: dict[int, dict] = {}
    next_fd = [10]
    result_buf = bytearray()
    result_created = [existing_result is not None]
    writes: list[tuple[int, int, bytes]] = []
    unexpected_syscalls: list[int] = []
    opened_mem_flags: list[int] = []
    mem_wr_count = [0]

    def read_cstr(ptr: int) -> str:
        b = bytearray()
        while len(b) < 256:
            ch = mu.mem_read(ptr + len(b), 1)[0]
            if ch == 0:
                break
            b.append(ch)
        return b.decode("utf8", errors="replace")

    def on_svc(uc, intno, _):
        nr = uc.reg_read(A.UC_ARM64_REG_X8)
        x0 = uc.reg_read(A.UC_ARM64_REG_X0)
        x1 = uc.reg_read(A.UC_ARM64_REG_X1)
        x2 = uc.reg_read(A.UC_ARM64_REG_X2)
        x3 = uc.reg_read(A.UC_ARM64_REG_X3)
        if nr == 56:  # openat
            path = read_cstr(x1)
            flags = x2 & 0xFFFFFFFF
            if path == RESULT_PATH:
                if (flags & 0xC0) == 0xC0 and result_created[0]:
                    uc.reg_write(A.UC_ARM64_REG_X0, (-17) & 0xFFFFFFFFFFFFFFFF)  # -EEXIST
                    return
                result_created[0] = True
                fd = next_fd[0]
                next_fd[0] += 1
                fds[fd] = {"kind": "result", "pos": 0}
                uc.reg_write(A.UC_ARM64_REG_X0, fd)
            elif path == "/proc/self/maps":
                fd = next_fd[0]
                next_fd[0] += 1
                fds[fd] = {"kind": "maps", "data": proc.maps_text.encode("utf8"), "pos": 0}
                uc.reg_write(A.UC_ARM64_REG_X0, fd)
            elif path == "/proc/self/mem":
                opened_mem_flags.append(flags)
                fd = next_fd[0]
                next_fd[0] += 1
                fds[fd] = {"kind": "mem", "flags": flags}
                uc.reg_write(A.UC_ARM64_REG_X0, fd)
            else:
                uc.reg_write(A.UC_ARM64_REG_X0, (-2) & 0xFFFFFFFFFFFFFFFF)
        elif nr == 57:  # close
            fds.pop(x0 & 0xFFFFFFFF, None)
            uc.reg_write(A.UC_ARM64_REG_X0, 0)
        elif nr == 63:  # read
            ent = fds.get(x0 & 0xFFFFFFFF)
            if not ent or ent["kind"] != "maps":
                uc.reg_write(A.UC_ARM64_REG_X0, (-9) & 0xFFFFFFFFFFFFFFFF)
                return
            pos = ent["pos"]
            chunk = ent["data"][pos:pos + x2]
            if chunk:
                uc.mem_write(x1, chunk)
                ent["pos"] += len(chunk)
            uc.reg_write(A.UC_ARM64_REG_X0, len(chunk))
        elif nr == 64:  # write
            ent = fds.get(x0 & 0xFFFFFFFF)
            if not ent or ent["kind"] != "result":
                uc.reg_write(A.UC_ARM64_REG_X0, (-9) & 0xFFFFFFFFFFFFFFFF)
                return
            data = bytes(uc.mem_read(x1, x2))
            result_buf.extend(data)
            uc.reg_write(A.UC_ARM64_REG_X0, len(data))
        elif nr == 67:  # pread64
            ent = fds.get(x0 & 0xFFFFFFFF)
            if not ent or ent["kind"] != "mem":
                uc.reg_write(A.UC_ARM64_REG_X0, (-9) & 0xFFFFFFFFFFFFFFFF)
                return
            data = proc.mem_read(x3, x2)
            if data is None:
                uc.reg_write(A.UC_ARM64_REG_X0, (-14) & 0xFFFFFFFFFFFFFFFF)
                return
            uc.mem_write(x1, data)
            uc.reg_write(A.UC_ARM64_REG_X0, len(data))
        elif nr == 68:  # pwrite64
            ent = fds.get(x0 & 0xFFFFFFFF)
            if not ent or ent["kind"] != "mem" or (ent["flags"] & 3) == O_RDONLY:
                uc.reg_write(A.UC_ARM64_REG_X0, (-9) & 0xFFFFFFFFFFFFFFFF)
                return
            mem_wr_count[0] += 1
            if fail_write_after is not None and mem_wr_count[0] == fail_write_after + 1:
                uc.reg_write(A.UC_ARM64_REG_X0, (-5) & 0xFFFFFFFFFFFFFFFF)  # -EIO
                return
            data = bytes(uc.mem_read(x1, x2))
            if not proc.mem_write(x3, data):
                uc.reg_write(A.UC_ARM64_REG_X0, (-14) & 0xFFFFFFFFFFFFFFFF)
                return
            writes.append((x3, len(data), data))
            uc.reg_write(A.UC_ARM64_REG_X0, len(data))
        elif nr == 175:  # geteuid
            uc.reg_write(A.UC_ARM64_REG_X0, 0)
        else:
            unexpected_syscalls.append(nr)
            uc.reg_write(A.UC_ARM64_REG_X0, (-38) & 0xFFFFFFFFFFFFFFFF)

    mu.hook_add(UC_HOOK_INTR, on_svc)
    mu.reg_write(A.UC_ARM64_REG_SP, STACK_TOP)
    mu.reg_write(A.UC_ARM64_REG_LR, STOP_ADDR)
    mu.emu_start(inits[0], STOP_ADDR, count=500000)

    return {
        "result_bytes": bytes(result_buf),
        "text": bytes(result_buf).decode("utf8", errors="replace"),
        "writes": writes,
        "opened_mem_flags": opened_mem_flags,
        "unexpected_syscalls": unexpected_syscalls,
        "fds_open": dict(fds),
    }


def run_elf_suite(design: dict, libs: dict[int, Path], mpr_bytes: bytes) -> tuple[int, list[str]]:
    template = MprProcess(mpr_bytes)
    BASE = template.base
    code_sites = [(int(s["va"], 16), bytes.fromhex(s["stock"]), bytes.fromhex(s["new"])) for s in design["sites"]]
    data_sites = [(int(s["va"], 16), bytes.fromhex(s["stock"]), bytes.fromhex(s["new"])) for s in design["data_sites"]]
    all_sites = code_sites + data_sites

    fails: list[str] = []
    checks = [0]

    def check(cond: bool, msg: str):
        checks[0] += 1
        if not cond:
            fails.append(msg)

    def mem_matches(proc: MprProcess, applied_vas: set[int]) -> bool:
        expected = MprProcess(mpr_bytes)
        for va, _, new in all_sites:
            if va in applied_vas:
                assert expected.mem_write(BASE + va, new)
        for pa in set(proc.written) | set(expected.written):
            if bytes(proc.page(pa)) != bytes(expected.page(pa)):
                return False
        return True

    ALL_VA = {va for va, _, _ in all_sites}

    # 1. Level 18 read-only check on stock
    p = template.clone()
    r = run_elf(libs[18], p)
    check(not r["unexpected_syscalls"] and not r["fds_open"], "level 18 clean syscalls/fds")
    check(r["opened_mem_flags"] == [O_RDONLY], "level 18 opens /proc/self/mem O_RDONLY")
    check(not r["writes"] and not p.written, "level 18 writes zero bytes")
    check("== level 18 verdict: READY:" in r["text"] and "== done, bytes written before this line: " in r["text"],
          "level 18 READY verdict and complete trailer")

    # 2. Level 19 apply on stock
    p = template.clone()
    r = run_elf(libs[19], p)
    check(not r["unexpected_syscalls"] and not r["fds_open"], "level 19 clean syscalls/fds")
    check(r["opened_mem_flags"] == [O_RDWR], "level 19 opens /proc/self/mem O_RDWR")
    check("DONE: every site holds the target bytes (apply)" in r["text"], "level 19 DONE")
    check(len(r["writes"]) == len(all_sites), f"level 19 performed {len(all_sites)} writes")
    check([w[0] - BASE for w in r["writes"]] == [s[0] for s in all_sites], "level 19 writes code first, data second")
    check(mem_matches(p, ALL_VA), "level 19 memory matches patched state")

    # 3. Level 19 idempotent on applied + level 18 reports APPLIED
    r18a = run_elf(libs[18], p)
    check("== level 18 verdict: APPLIED:" in r18a["text"] and not r18a["writes"], "level 18 APPLIED after apply")
    r19b = run_elf(libs[19], p)
    check("NOTHING TO DO:" in r19b["text"] and not r19b["writes"], "level 19 idempotent NOTHING TO DO")

    # 4. Level 20 putback restores stock cleanly in reverse order
    r20 = run_elf(libs[20], p)
    check("DONE: every site holds the target bytes (put back)" in r20["text"], "level 20 DONE")
    check([w[0] - BASE for w in r20["writes"]] == [s[0] for s in reversed(all_sites)], "level 20 reverses order (data first, code last)")
    check(mem_matches(p, set()), "level 20 restores exact stock memory")

    # 5. Level 20 idempotent on stock
    r20b = run_elf(libs[20], p)
    check("NOTHING TO DO:" in r20b["text"] and not r20b["writes"], "level 20 idempotent on stock")

    # 6. Refusal on existing result file (O_EXCL guard)
    p = template.clone()
    rx = run_elf(libs[19], p, existing_result=b"old")
    check(not rx["writes"] and not rx["result_bytes"] and not p.written, "existing result file stops before any write")

    # 7. Refusal on 1-bit code guard tamper and 1-bit data guard tamper
    g_va = int(design["guard"]["va"], 16)
    for tag, bad_va in [("code guard", g_va), ("data guard 4K", int(design["data_guards"][0]["va"], 16)), ("data guard FHD", int(design["data_guards"][1]["va"], 16))]:
        p = template.clone()
        cur = p.mem_read(BASE + bad_va, 1)[0]
        p.mem_write(BASE + bad_va, bytes([cur ^ 1]))
        p.written.clear()
        rb = run_elf(libs[19], p)
        check("!! " in rb["text"] and "nothing is written" in rb["text"] and not rb["writes"] and not p.written,
              f"{tag} 1-bit tamper refuses with zero writes")

    # 8. Refusal when PR #22 cardspeed_a7iv_v1 (0x105ba4 / 0x105c44) is already patched
    for pr22_va in (0x105BA4, 0x105C44):
        p = template.clone()
        p.mem_write(BASE + pr22_va, bytes.fromhex("1f2003d5"))
        p.written.clear()
        rc = run_elf(libs[19], p)
        check("!! " in rc["text"] and "nothing is written" in rc["text"] and not rc["writes"] and not p.written,
              f"PR #22 site {pr22_va:#x} patched refuses safely")

    # 9. Mid-apply write failure rolls back every previous write
    for fail_at in (1, 5, 9):
        p = template.clone()
        rf = run_elf(libs[19], p, fail_write_after=fail_at)
        check("NOT DONE: a step failed; every site this run touched was put back" in rf["text"],
              f"mid-apply fault after {fail_at} writes triggers full rollback")
        check(mem_matches(p, set()), f"mid-apply fault after {fail_at} writes restores stock memory")

    return checks[0], fails
