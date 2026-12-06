"""Sony A7 IV (ILCE-7M4) 6.02: tiered V30/V60 safe card-speed cap (<= 400 Mbps allowed on slower cards, >= 500 Mbps blocked),
derived from libmpr.so and verified by running RateCheck::GetMediaTransferRateInh end-to-end in Unicorn.

  python build_cardspeed400_a7iv.py LIBMPR.so OUT.json
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import (
    UC_ARM64_REG_CPACR_EL1,
    UC_ARM64_REG_LR,
    UC_ARM64_REG_SP,
    UC_ARM64_REG_W0,
    UC_ARM64_REG_X0,
    UC_ARM64_REG_X1,
    UC_ARM64_REG_X2,
    UC_ARM64_REG_X3,
)

LIBMPR_SHA256 = "1a7a8007828810f948eb4fb95b9a269176355553a69977f6d8f2ae59516f5532"

# PT_LOAD[1] VA - file_off delta on A7 IV 6.02 libmpr.so
DATA_DELTA = 0x10000

# Code sites (PT_LOAD[0], r-xp, VA == file_off) - disjoint from PR #22's cardspeed sites (0x105ba4, 0x105c44)
CODE_SITES = [
    (0x105C24, "00328052", "000f8052", "mov w0, #0x190 -> mov w0, #0x78 (rateClass 3: 400 -> 120 Mbps V30 threshold)"),
    (0x105C34, "e1179f1a", "21008052", "cset w1, eq -> mov w1, #1 (rateClass 3: accept V30 UHS-I as well as UHS-II)"),
]

# Data table sites (PT_LOAD[1], rw-p, file_off = VA - 0x10000):
# Reclassify single-card <= 400 Mbps All-Intra modes from rateClass 4 (V90) to rateClass 3 (V30/V60),
# while leaving 50p 500M (0x30f8c9), 60p 600M (0x30f8b1), dual=1 rows, and S&Q 120p (1000M-1200M) untouched.
DATA_GUARDS = [
    (0x30F8A8, 120, "RateCheck Normal_AVC_Intra_4K table (10 rows x 12 bytes)"),
    (0x30FB90, 120, "RateCheck Normal_AVC_Intra_FHD table (10 rows x 12 bytes)"),
]
DATA_SITES = [
    (0x30F8E1, "04", "03", "Normal_AVC_Intra_4K 24p 240M (vq=15, dual=0): rateClass 4 -> 3"),
    (0x30F8F9, "04", "03", "Normal_AVC_Intra_4K 30p 300M (vq=16, dual=0): rateClass 4 -> 3"),
    (0x30F911, "04", "03", "Normal_AVC_Intra_4K 25p 250M (vq=20, dual=0): rateClass 4 -> 3"),
    (0x30FB99, "04", "03", "Normal_AVC_Intra_FHD 60p 222M (vq=51, dual=0): rateClass 4 -> 3"),
    (0x30FBB1, "04", "03", "Normal_AVC_Intra_FHD 50p 185M (vq=50, dual=0): rateClass 4 -> 3"),
    (0x30FBC9, "04", "03", "Normal_AVC_Intra_FHD 24p  89M (vq=47, dual=0): rateClass 4 -> 3"),
    (0x30FBE1, "04", "03", "Normal_AVC_Intra_FHD 30p 111M (vq=49, dual=0): rateClass 4 -> 3"),
    (0x30FBF9, "04", "03", "Normal_AVC_Intra_FHD 25p  93M (vq=48, dual=0): rateClass 4 -> 3"),
]


def load_libmpr_into_unicorn(raw, elf, patched=False):
    IMG = 0x10000000
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.reg_write(UC_ARM64_REG_CPACR_EL1, mu.reg_read(UC_ARM64_REG_CPACR_EL1) | (3 << 20))
    mu.mem_map(IMG, 0x500000)

    loads = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
    for s in loads:
        off, va, fsz = s["p_offset"], s["p_vaddr"], s["p_filesz"]
        mu.mem_write(IMG + va, raw[off:off + fsz])

    rela_dyn = elf.get_section_by_name(".rela.dyn")
    for r in rela_dyn.iter_relocations():
        if r["r_info_type"] == 1027:
            mu.mem_write(IMG + r["r_offset"], struct.pack("<Q", IMG + r["r_addend"]))

    symtab = list(elf.get_section_by_name(".dynsym").iter_symbols())
    rela_plt = elf.get_section_by_name(".rela.plt")
    plt_hooks = {}
    for r in rela_plt.iter_relocations():
        sym = symtab[r["r_info_sym"]]
        if sym["st_value"]:
            mu.mem_write(IMG + r["r_offset"], struct.pack("<Q", IMG + sym["st_value"]))
        else:
            plt_hooks[sym.name] = r["r_offset"]

    tramp_base = 0x2F000000
    mu.mem_map(tramp_base, 0x10000)
    tramps = {}
    for i, (name, got_off) in enumerate(sorted(plt_hooks.items())):
        taddr = tramp_base + i * 16
        mu.mem_write(taddr, bytes.fromhex("c0035fd6"))  # ret
        mu.mem_write(IMG + got_off, struct.pack("<Q", taddr))
        tramps[name] = taddr

    if patched:
        for va, _, new_hex, _ in CODE_SITES:
            mu.mem_write(IMG + va, bytes.fromhex(new_hex))
        for va, _, new_hex, _ in DATA_SITES:
            mu.mem_write(IMG + va, bytes.fromhex(new_hex))

    mu.mem_map(0x20000000, 0x100000)  # stack + params
    mu.mem_map(0x30000000, 0x1000)    # stop page
    return mu, IMG, tramps["Fsys_GetDriveInfo"], tramps["memcpy"]


def eval_rate_check(mu, IMG, fsys_tramp, memcpy_tramp, card_rate, card_type, capture_type, codec_type, vquality, frame_rate, dual_rec=0, snq_fps=6):
    state = {"rate": card_rate, "type": card_type}

    def hook_code(u, addr, size, _):
        if addr == fsys_tramp:
            buf = u.reg_read(UC_ARM64_REG_X1)
            u.mem_write(buf + 0x64, struct.pack("<I", state["rate"]))
            u.mem_write(buf + 0x68, struct.pack("<H", state["type"]))
            u.reg_write(UC_ARM64_REG_W0, 0)
        elif addr == memcpy_tramp:
            dst = u.reg_read(UC_ARM64_REG_X0)
            src = u.reg_read(UC_ARM64_REG_X1)
            n = u.reg_read(UC_ARM64_REG_X2)
            u.mem_write(dst, bytes(u.mem_read(src, n)))

    hk = mu.hook_add(UC_HOOK_CODE, hook_code)
    try:
        param = 0x20010000
        ok_ptr = 0x20020000
        inh_ptr = 0x20020010
        mu.mem_write(param, b"\x00" * 0x1D8)
        mu.mem_write(param + 0x3C, struct.pack("<I", capture_type))   # 0=Normal, 1=SnQ
        mu.mem_write(param + 0x178, struct.pack("<I", codec_type))    # 0=AVC Long 4K, 1=AVC Long FHD, 5=HEVC Long 4K, 9=AVC Intra 4K, 10=AVC Intra FHD
        mu.mem_write(param + 0x17C, struct.pack("<I", vquality))
        mu.mem_write(param + 0x180, struct.pack("<I", frame_rate))
        mu.mem_write(param + 0x198, struct.pack("<I", snq_fps))
        mu.mem_write(param + 0x1A6, struct.pack("<B", dual_rec))
        mu.mem_write(ok_ptr, b"\x00")
        mu.mem_write(inh_ptr, struct.pack("<I", 0xFFFFFFFF))

        mu.reg_write(UC_ARM64_REG_SP, 0x20080000)
        mu.reg_write(UC_ARM64_REG_LR, 0x30000000)
        mu.reg_write(UC_ARM64_REG_X0, ord("A"))
        mu.reg_write(UC_ARM64_REG_X1, param)
        mu.reg_write(UC_ARM64_REG_X2, ok_ptr)
        mu.reg_write(UC_ARM64_REG_X3, inh_ptr)
        mu.emu_start(IMG + 0x105A64, 0x30000000, count=20000)
        inh = struct.unpack("<I", bytes(mu.mem_read(inh_ptr, 4)))[0]
        ok = mu.mem_read(ok_ptr, 1)[0]
        ret = mu.reg_read(UC_ARM64_REG_W0)
        return inh, ok, ret
    finally:
        mu.hook_del(hk)


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: build_cardspeed400_a7iv.py LIBMPR.so OUT.json")
    libmpr_path, out_path = Path(sys.argv[1]), Path(sys.argv[2])
    b = libmpr_path.read_bytes()
    sha = hashlib.sha256(b).hexdigest()
    assert sha == LIBMPR_SHA256, f"unexpected libmpr.so sha256 {sha}"
    elf = ELFFile(libmpr_path.open("rb"))

    sym = next(
        s
        for sec in (".dynsym", ".symtab")
        if elf.get_section_by_name(sec)
        for s in elf.get_section_by_name(sec).iter_symbols()
        if "GetMediaTransferRateInh" in s.name
    )
    F, SZ = sym["st_value"], sym["st_size"]
    assert F == 0x105A64 and SZ == 604
    HELPER = F - 32
    assert HELPER == 0x105A44

    loads = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
    assert loads[0]["p_offset"] == 0 and loads[0]["p_vaddr"] == 0
    assert loads[1]["p_vaddr"] - loads[1]["p_offset"] == DATA_DELTA

    rela = elf.get_section_by_name(".rela.dyn")
    for r in rela.iter_relocations():
        off = r["r_offset"]
        assert not (HELPER <= off < F + SZ), f"unexpected reloc in code guard: {off:#x}"
        for gva, glen, _ in DATA_GUARDS:
            assert not (gva <= off < gva + glen), f"unexpected reloc in data guard: {off:#x}"

    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    ins = {i.address: i for i in md.disasm(b[F:F + SZ], F)}
    assert ins[0x105C24].mnemonic == "mov" and ins[0x105C24].op_str == "w0, #0x190"
    assert ins[0x105C34].mnemonic == "cset" and ins[0x105C34].op_str == "w1, eq"
    for va, old_hex, new_hex, _ in CODE_SITES:
        assert b[va:va + 4] == bytes.fromhex(old_hex)
        assert old_hex != new_hex
    for va, old_hex, new_hex, _ in DATA_SITES:
        foff = va - DATA_DELTA
        assert b[foff:foff + 1] == bytes.fromhex(old_hex)
        assert old_hex != new_hex

    CARDS = {
        "c10": (80, 3),
        "v30": (240, 3),
        "v60": (480, 4),
        "v90": (720, 4),
        "cfx": (1600, 4),
    }
    PROFILES = [
        # XAVC S 4K Long-GOP (codec=0)
        ("XAVC S 4K 24p 100M", 0, 0, 12, 1, 0, 6, 100, {"c10": (0x1000, 0x1000), "v30": (0, 0), "v60": (0, 0), "v90": (0, 0)}),
        ("XAVC S 4K 120p 280M", 0, 0, 22, 9, 0, 6, 280, {"c10": (0x2000, 0x2000), "v30": (0x2000, 0), "v60": (0, 0), "v90": (0, 0)}),
        # XAVC HS 4K Long-GOP (codec=5)
        ("XAVC HS 4K 24p 100M", 0, 5, 12, 1, 0, 6, 100, {"c10": (0x1000, 0x1000), "v30": (0, 0), "v60": (0, 0)}),
        ("XAVC HS 4K 120p 200M", 0, 5, 22, 9, 0, 6, 200, {"c10": (0x2000, 0x2000), "v30": (0x2000, 0), "v60": (0, 0)}),
        # XAVC S-I HD (codec=10, dual=0): 89M-222M -> moved rateClass 4 -> 3
        ("XAVC S-I HD 24p 89M",  0, 10, 47, 1, 0, 6, 89,  {"c10": (0x4000, 0x2000), "v30": (0x4000, 0), "v60": (0x4000, 0), "v90": (0, 0)}),
        ("XAVC S-I HD 60p 222M", 0, 10, 51, 7, 0, 6, 222, {"c10": (0x4000, 0x2000), "v30": (0x4000, 0), "v60": (0x4000, 0), "v90": (0, 0)}),
        # XAVC S-I 4K <= 300M (codec=9, dual=0): moved rateClass 4 -> 3 (unlocked for V30 + V60)
        ("XAVC S-I 4K 24p 240M", 0, 9, 15, 1, 0, 6, 240, {"c10": (0x4000, 0x2000), "v30": (0x4000, 0), "v60": (0x4000, 0), "v90": (0, 0)}),
        ("XAVC S-I 4K 25p 250M", 0, 9, 20, 2, 0, 6, 250, {"c10": (0x4000, 0x2000), "v30": (0x4000, 0), "v60": (0x4000, 0), "v90": (0, 0)}),
        ("XAVC S-I 4K 30p 300M", 0, 9, 16, 3, 0, 6, 300, {"c10": (0x4000, 0x2000), "v30": (0x4000, 0), "v60": (0x4000, 0), "v90": (0, 0)}),
        # XAVC S-I 4K >= 500M (codec=9, dual=0): kept at rateClass 4 (refused on V30 & V60, allowed on V90)
        ("XAVC S-I 4K 50p 500M", 0, 9, 19, 5, 0, 6, 500, {"v30": (0x4000, 0x4000), "v60": (0x4000, 0x4000), "v90": (0, 0)}),
        ("XAVC S-I 4K 60p 600M", 0, 9, 17, 7, 0, 6, 600, {"v30": (0x4000, 0x4000), "v60": (0x4000, 0x4000), "v90": (0, 0)}),
        # Dual-slot AVC Intra 4K (dual=1): kept at rateClass 5 (VPG200) -> only CFexpress passes
        ("XAVC S-I 4K 24p dual", 0, 9, 15, 1, 1, 6, 480, {"v60": (0x8000, 0x8000), "v90": (0x8000, 0x8000), "cfx": (0, 0)}),
        # S&Q AVC Intra 4K (capture=1) 60fps 600M: rateClass 4 (V90) -> V30/V60 blocked, V90 allowed
        ("S&Q AVC-I 4K 24p 600M", 1, 9, 15, 1, 0, 12, 600, {"v30": (0x4000, 0x4000), "v60": (0x4000, 0x4000), "v90": (0, 0), "cfx": (0, 0)}),
        # Missing from tables -> still refused with 0x400
        ("Missing mode (vq=255)", 0, 9, 255, 7, 0, 6, 0, {"v30": (0x400, 0x400), "v90": (0x400, 0x400)}),
    ]

    mu_stock, IMG_s, fs_s, mc_s = load_libmpr_into_unicorn(b, elf, patched=False)
    mu_patch, IMG_p, fs_p, mc_p = load_libmpr_into_unicorn(b, elf, patched=True)

    rows = []
    for label, cap, codec, vq, fps, dual, snq_fps, mbps, checks in PROFILES:
        for cname, (exp_s, exp_p) in checks.items():
            crate, ctype = CARDS[cname]
            got_s, ok_s, ret_s = eval_rate_check(mu_stock, IMG_s, fs_s, mc_s, crate, ctype, cap, codec, vq, fps, dual, snq_fps)
            got_p, ok_p, ret_p = eval_rate_check(mu_patch, IMG_p, fs_p, mc_p, crate, ctype, cap, codec, vq, fps, dual, snq_fps)
            assert got_s == exp_s, f"{label} on {cname} stock: got {got_s:#x}, want {exp_s:#x}"
            assert got_p == exp_p, f"{label} on {cname} patched: got {got_p:#x}, want {exp_p:#x}"
            want_ret = 3 if exp_s == 0x400 else 0
            assert ret_s == want_ret and ret_p == want_ret, f"{label} on {cname}: ret=({ret_s},{ret_p})"
            assert ok_s in (0, 1) and ok_p in (0, 1), f"{label} on {cname}: ok=({ok_s},{ok_p})"
            rows.append([label, cname, mbps, f"{got_s:#x}", f"{got_p:#x}"])

    out = {
        "design": "cardspeed400_a7iv_v1",
        "build": "a7iv_602",
        "camera": "ILCE-7M4 (A7 IV), firmware 6.02",
        "title": "Tiered <= 400 Mbps card-speed cap on V30/V60 cards (offline-emulated only, NOT yet run on physical A7 IV hardware): unlocks XAVC HS/S <= 300M on V30 and XAVC S-I HD 89M-222M + XAVC S-I 4K 24p/25p/30p 240M-300M on V30/V60 while keeping XAVC S-I 4K 50p 500M / 60p 600M, dual-slot, and S&Q 120fps blocked.",
        "generated_by": "build_cardspeed400_a7iv.py",
        "artifact_sha256": {"libmpr.so": sha},
        "function": {"va": hex(F), "size": SZ, "file_off": hex(F)},
        "compare_helper": hex(HELPER),
        "sites": [
            {
                "va": hex(va),
                "file_off": hex(va),
                "len": 4,
                "stock": old_hex,
                "new": new_hex,
                "label": label,
            }
            for va, old_hex, new_hex, label in CODE_SITES
        ],
        "guard": {
            "va": hex(HELPER),
            "file_off": hex(HELPER),
            "len": (F + SZ) - HELPER,
            "stock": b[HELPER:F + SZ].hex(),
            "about": "the compare helper (0x105a44) and full RateCheck::GetMediaTransferRateInh (0x105a64..0x105cc0), disjoint from cardspeed_a7iv_v1 sites (0x105ba4, 0x105c44)",
        },
        "data_guards": [
            {
                "va": hex(gva),
                "file_off": hex(gva - DATA_DELTA),
                "len": glen,
                "stock": b[gva - DATA_DELTA:gva - DATA_DELTA + glen].hex(),
                "label": label,
            }
            for gva, glen, label in DATA_GUARDS
        ],
        "data_sites": [
            {
                "va": hex(va),
                "file_off": hex(va - DATA_DELTA),
                "len": 1,
                "stock": old_hex,
                "new": new_hex,
                "label": label,
            }
            for va, old_hex, new_hex, label in DATA_SITES
        ],
        "elf_header": {"stock": b[:64].hex()},
        "verify": {
            "ok": True,
            "method": "RateCheck::GetMediaTransferRateInh executed end-to-end in AArch64 Unicorn on stock vs patched A7 IV 6.02 libmpr.so across Class 10 / V30 / V60 / V90 / CFexpress cards",
            "cases": len(rows),
            "rows": rows,
        },
    }
    out_path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf8")
    print(f"Wrote {out_path} ({len(rows)} Unicorn checks passed)")


if __name__ == "__main__":
    main()
