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
HELPER = CT6 / "helper"
DESIGNS = ROOT / "windows/tools/modding/designs"
CONTRIB = ROOT / "contrib/a7iv/ddxbase"

sys.path.insert(0, str(CT6.parent / "CT1_usb_first_contact"))
sys.path.insert(0, str(CT6))
import ct6_level1_run as R  # noqa: E402
import open_gate_apply as A  # noqa: E402


class DdxBaseA7IVTests(unittest.TestCase):
    def test_libraries_present_and_pinned(self):
        expected = [
            (16, "ddxbase_a7iv_cave_v1", A.DDX_CAVE[2]),
            (17, "ddxbase_a7iv_cave_v1", A.DDX_CAVE_PB[2]),
            (16, "ddxbase_a7iv_commit_v1", A.DDX_COMMIT[2]),
            (17, "ddxbase_a7iv_commit_v1", A.DDX_COMMIT_PB[2]),
        ]
        for lvl, design, apply_sha in expected:
            self.assertIn(design, R.DESIGN_LIBS)
            self.assertIn(lvl, R.DESIGN_LIBS[design])
            fname, run_sha = R.DESIGN_LIBS[design][lvl]
            self.assertEqual(run_sha, apply_sha, f"{design} level {lvl}")
            so_path = HELPER / fname
            self.assertTrue(so_path.is_file(), f"missing {so_path}")
            got = hashlib.sha256(so_path.read_bytes()).hexdigest()
            self.assertEqual(got, run_sha, f"sha mismatch on {fname}")

    def test_elf_abi_matches_a7iv_helpers(self):
        for design in ("ddxbase_a7iv_cave_v1", "ddxbase_a7iv_commit_v1"):
            for lvl in (16, 17):
                so_path = HELPER / R.DESIGN_LIBS[design][lvl][0]
                elf = so_path.read_bytes()
                self.assertEqual(elf[:4], b"\x7fELF")
                self.assertEqual(elf[4], 2)  # 64-bit
                self.assertEqual(struct.unpack_from("<H", elf, 16)[0], 3)    # ET_DYN
                self.assertEqual(struct.unpack_from("<H", elf, 18)[0], 183)  # EM_AARCH64
                off, es, num = struct.unpack_from("<Q", elf, 0x20)[0], *struct.unpack_from("<HH", elf, 0x36)
                ph = [struct.unpack_from("<IIQQQQQQ", elf, off + k * es) for k in range(num)]
                va2off = lambda va: next(p[2] + va - p[3] for p in ph if p[0] == 1 and p[3] <= va < p[3] + p[5])
                dyn = next(p for p in ph if p[0] == 2)
                tags, needed = {}, []
                for o in range(dyn[2], dyn[2] + dyn[5], 16):
                    t, v = struct.unpack_from("<qQ", elf, o)
                    if t == 0:
                        break
                    needed.append(v) if t == 1 else tags.__setitem__(t, v)
                cstr = lambda o: elf[o:elf.index(b"\0", o)].decode()
                self.assertEqual([cstr(va2off(tags[5]) + n) for n in needed], ["libsencore.so"])
                self.assertEqual(cstr(va2off(tags[5]) + tags[14]), "libJit.so")  # DT_SONAME
                self.assertEqual(tags[27], 8)  # DT_INIT_ARRAYSZ == 1 constructor

    def test_design_jsons(self):
        cave = json.loads((DESIGNS / "ddxbase_a7iv_cave_v1.json").read_text(encoding="utf-8"))
        commit = json.loads((DESIGNS / "ddxbase_a7iv_commit_v1.json").read_text(encoding="utf-8"))
        self.assertEqual(cave["design"], "ddxbase_a7iv_cave_v1")
        self.assertEqual(len(cave["sites"]), 39)
        self.assertEqual(len(cave["guards"]), 2)
        self.assertEqual(cave["sites"][0]["ram_address"], "0xb10f40")
        self.assertTrue(all(s["old"] == "00000000" for s in cave["sites"]))
        self.assertEqual(commit["design"], "ddxbase_a7iv_commit_v1")
        self.assertEqual(len(commit["sites"]), 1)
        self.assertEqual(len(commit["guards"]), 2)
        self.assertEqual(commit["sites"][0]["ram_address"], "0x7d9ea4")
        self.assertEqual(commit["sites"][0]["old"], "2b46fff7")
        self.assertEqual(commit["sites"][0]["new"], "37f34cb8")

    def test_desktop_options_and_launchers(self):
        opts = json.loads((ROOT / "desktop/kit_options.json").read_text(encoding="utf-8"))
        action_args = [tuple(a["args"]) for a in opts["actions"]]
        self.assertIn(("--ddx-fix-only",), action_args)
        self.assertIn(("--ddx-fix-putback",), action_args)
        box_args = [tuple(b["args"]) for b in opts["boxes"]]
        self.assertIn(("--ddx-fix",), box_args)
        for p in (
            ROOT / "macos/ddx_fix_apply.command",
            ROOT / "macos/ddx_fix_putback.command",
            ROOT / "windows/ddx_fix_apply.cmd",
            ROOT / "windows/ddx_fix_putback.cmd",
            CONTRIB / "README.md",
            CONTRIB / "emu_ddxbase_a7iv.py",
            CONTRIB / "build_ddxbase_a7iv.py",
            CONTRIB / "emulation_result_ddxbase_a7iv.txt",
        ):
            self.assertTrue(p.is_file(), f"missing {p}")

    def test_apply_selftest_and_order(self):
        # 1. Standalone apply: cave FIRST, commit SECOND
        r = subprocess.run(
            [sys.executable, "-I", "-B", str(CT6 / "open_gate_apply.py"), "--ddx-fix-only", "--selftest"],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("step 1: level 16, ddxbase_a7iv_cave_v1", r.stdout)
        self.assertIn("step 2: level 16, ddxbase_a7iv_commit_v1", r.stdout)
        self.assertIn("The 2 steps in ONE session on the simulated camera: every check passed", r.stdout)

        # 2. Standalone putback: commit FIRST, cave SECOND
        r = subprocess.run(
            [sys.executable, "-I", "-B", str(CT6 / "open_gate_apply.py"), "--ddx-fix-putback", "--selftest"],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("step 1: level 17, ddxbase_a7iv_commit_v1", r.stdout)
        self.assertIn("step 2: level 17, ddxbase_a7iv_cave_v1", r.stdout)
        self.assertIn("The 2 steps in ONE session on the simulated camera: every check passed", r.stdout)

        # 3. Combined 4K open gate + --ddx-fix
        r = subprocess.run(
            [sys.executable, "-I", "-B", str(CT6 / "open_gate_apply.py"), "--ntsc", "--nr-on", "--ddx-fix", "--selftest"],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("step 7: level 16, ddxbase_a7iv_cave_v1", r.stdout)
        self.assertIn("step 8: level 16, ddxbase_a7iv_commit_v1", r.stdout)
        self.assertIn("The 8 steps in ONE session on the simulated camera: every check passed", r.stdout)

    def test_unicorn_emulation_if_firmware_provided(self):
        cp_path = os.environ.get("A7IV_CPAPP_B")
        if not cp_path or not Path(cp_path).is_file():
            self.skipTest("Set A7IV_CPAPP_B=/path/to/cpapp-b.bin to run full Unicorn emulation")
        spec = importlib.util.spec_from_file_location("build_ddxbase_a7iv", str(CONTRIB / "build_ddxbase_a7iv.py"))
        B = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(B)
        cp = Path(cp_path).read_bytes()
        rows_cave, rows_main = B.build_tables(cp)
        built = {
            "cave_apply": HELPER / "libJit_level16_ddxbase_a7iv_cave_v1.so",
            "cave_putback": HELPER / "libJit_level17_ddxbase_a7iv_cave_v1.so",
            "commit_apply": HELPER / "libJit_level16_ddxbase_a7iv_commit_v1.so",
            "commit_putback": HELPER / "libJit_level17_ddxbase_a7iv_commit_v1.so",
        }
        elf_lines = B.emulate_all(cp, built, rows_cave, rows_main)
        thumb_lines, _ = B.T.run_all_tests(cp)
        self.assertEqual(len(elf_lines), 7)
        self.assertEqual(len(thumb_lines), 14)


if __name__ == "__main__":
    unittest.main()
