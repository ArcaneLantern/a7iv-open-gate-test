"""Offline verification and AArch64 Unicorn tests for cardspeed400_a7iv_v1 (A7 IV 6.02).

Offline-emulated only -- NOT yet run on physical hardware.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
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

DESIGN = ROOT / "windows/tools/modding/designs/cardspeed400_a7iv_v1.json"
CONTRIB_DESIGN = ROOT / "contrib/a7iv/cardspeed400/cardspeed400_a7iv_v1.json"
HAS_UNICORN = importlib.util.find_spec("unicorn") is not None


class CardSpeed400A7IVTests(unittest.TestCase):
    def test_libraries_present_and_pinned(self):
        self.assertIn("cardspeed400_a7iv_v1", R.DESIGN_LIBS)
        pins = R.DESIGN_LIBS["cardspeed400_a7iv_v1"]
        for lvl, step in ((18, app.CARDSPEED400_CHECK), (19, app.CARDSPEED400_APPLY), (20, app.CARDSPEED400_PUTBACK)):
            name, sha = pins[lvl]
            self.assertEqual(step[0], lvl)
            self.assertEqual(step[1], "cardspeed400_a7iv_v1")
            self.assertEqual(step[2], sha)
            self.assertEqual(c.sha256((CT6 / "helper" / name).read_bytes()), sha, f"level {lvl}")

    def test_design_sites_inside_guards_and_disjoint_from_cardspeed(self):
        self.assertEqual(DESIGN.read_text(encoding="utf8"), CONTRIB_DESIGN.read_text(encoding="utf8"))
        d = json.loads(DESIGN.read_text(encoding="utf8"))
        self.assertEqual(d["design"], "cardspeed400_a7iv_v1")
        self.assertEqual(d["build"], "a7iv_602")

        g = int(d["guard"]["va"], 16)
        stock = bytes.fromhex(d["guard"]["stock"])
        self.assertEqual(len(stock), d["guard"]["len"])
        self.assertEqual(len(d["sites"]), 2)
        for s in d["sites"]:
            va = int(s["va"], 16)
            self.assertTrue(g <= va and va + 4 <= g + len(stock))
            self.assertEqual(stock[va - g:va - g + 4].hex(), s["stock"])
            self.assertNotIn(va, (0x105BA4, 0x105C44))
        for cs_va in (0x105BA4, 0x105C44):
            self.assertTrue(g <= cs_va and cs_va + 4 <= g + len(stock))
            self.assertEqual(stock[cs_va - g:cs_va - g + 4].hex(), "600200b9")

        dguards = [(int(dg["va"], 16), bytes.fromhex(dg["stock"])) for dg in d["data_guards"]]
        self.assertEqual(len(d["data_sites"]), 8)
        for s in d["data_sites"]:
            va = int(s["va"], 16)
            self.assertEqual(s["stock"], "04")
            self.assertEqual(s["new"], "03")
            matched = [dg for dg in dguards if dg[0] <= va < dg[0] + len(dg[1])]
            self.assertEqual(len(matched), 1)
            gva, gbytes = matched[0]
            self.assertEqual(gbytes[va - gva:va - gva + 1].hex(), s["stock"])
        g4k_va, g4k_bytes = dguards[0]
        self.assertEqual(g4k_bytes[0x30F8B1 - g4k_va], 4)  # 60p 600M untouched
        self.assertEqual(g4k_bytes[0x30F8C9 - g4k_va], 4)  # 50p 500M untouched

    def test_ct6_result_parser_and_design_adapter_judge(self):
        ad = osn.DesignAdapter(R, c)
        prev_level, prev_design = R.LEVEL, R.DESIGN
        try:
            R.LEVEL, R.DESIGN = 18, "cardspeed400_a7iv_v1"
            body = (
                b"readcheck 1 level 18\neuid 0\n"
                b"== level 18: the encoder-side sites of cardspeed400_a7iv_v1, read-only\n"
                b"libmpr.so load base 0x7f60000000\n"
                b"libmpr.so mapped at 0x7f60000000-0x7f602ea000 r-xp, 10 entries\n"
                b"  lm 0 site 0x105c24 4 STOCK 00328052\n"
                b"== level 18 verdict: READY: stock\n"
                b"== done, bytes written before this line: "
            )
            facts = R.check_result(body + b"%d\n" % len(body))
            self.assertTrue(facts["header_ok"] and facts["complete"])
            self.assertEqual(facts["level18"]["verdict"], "READY")
            ok, txt, hard = ad.judge(app.CARDSPEED400_CHECK, facts)
            self.assertTrue(ok and not hard and "READY" in txt)

            R.LEVEL, R.DESIGN = 19, "cardspeed400_a7iv_v1"
            body = (
                b"readcheck 1 level 19\neuid 0\n"
                b"== level 19: apply the main-processor sites of cardspeed400_a7iv_v1\n"
                b"av-cam.bin at physical 0x0, 0 entries; libmpr.so mapped at 0x7f60000000-0x7f602ea000 r-xp, 10 entries\n"
                b"lm site 0x105c24: as expected\nlm site 0x105c24: written and read back\n"
                b"DONE: every site holds the target bytes (apply)\n"
                b"== done, bytes written before this line: "
            )
            facts = R.check_result(body + b"%d\n" % len(body))
            self.assertTrue(facts["complete"] and facts["level1920"]["done"])
            ok, txt, hard = ad.judge(app.CARDSPEED400_APPLY, facts)
            self.assertTrue(ok and not hard and txt == "done")
        finally:
            R.LEVEL, R.DESIGN = prev_level, prev_design

    def test_launchers_and_desktop_options(self):
        for name in ("cardspeed400_apply", "cardspeed400_putback"):
            self.assertTrue((ROOT / "macos" / f"{name}.command").is_file())
            self.assertTrue((ROOT / "windows" / f"{name}.cmd").is_file())
        d = json.loads((ROOT / "desktop/kit_options.json").read_text(encoding="utf8"))
        args = [tuple(a["args"]) for a in d["actions"]]
        for flag in ("--cardspeed400-check", "--cardspeed400-only", "--cardspeed400-putback"):
            self.assertIn((flag,), args)

    def test_cli_selftest_and_dry_run(self):
        for flag in ("--cardspeed400-check", "--cardspeed400-only", "--cardspeed400-putback"):
            for mode in ("--selftest", "--dry-run"):
                r = subprocess.run(
                    [sys.executable, "-I", "-B", str(CT6 / "open_gate_apply.py"), flag, mode],
                    capture_output=True, text=True, encoding="utf8", errors="replace",
                )
                self.assertEqual(r.returncode, 0, (flag, mode, r.stdout[-400:], r.stderr[-400:]))

    @unittest.skipUnless(HAS_UNICORN, "unicorn not installed")
    def test_unicorn_elf_lifecycle_and_guards(self):
        sys.path.insert(0, str(ROOT / "contrib/a7iv/cardspeed400"))
        import emu_cs400_a7iv  # noqa: E402

        design = json.loads(DESIGN.read_text(encoding="utf8"))
        libs = {
            lvl: CT6 / "helper" / R.DESIGN_LIBS["cardspeed400_a7iv_v1"][lvl][0]
            for lvl in (18, 19, 20)
        }
        libmpr_env = os.environ.get("A7IV_LIBMPR")
        if libmpr_env and Path(libmpr_env).is_file():
            mpr_bytes = Path(libmpr_env).read_bytes()
        else:
            mpr_bytes = emu_cs400_a7iv.sparse_libmpr_from_design(design)
        n_checks, fails = emu_cs400_a7iv.run_elf_suite(design, libs, mpr_bytes)
        self.assertEqual(fails, [], fails)
        self.assertGreaterEqual(n_checks, 20)

    def test_unicorn_ratecheck_on_firmware_if_present(self):
        libmpr_env = os.environ.get("A7IV_LIBMPR")
        if not (libmpr_env and Path(libmpr_env).is_file()):
            self.skipTest("Set A7IV_LIBMPR=/path/to/libmpr.so to run full RateCheck::GetMediaTransferRateInh Unicorn suite")
        if not HAS_UNICORN:
            self.skipTest("unicorn not installed")
        with tempfile.TemporaryDirectory() as td:
            out_json = Path(td) / "verify.json"
            r = subprocess.run(
                [sys.executable, "-B", str(ROOT / "contrib/a7iv/cardspeed400/build_cardspeed400_a7iv.py"), libmpr_env, str(out_json)],
                capture_output=True, text=True, encoding="utf8", errors="replace",
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(out_json.is_file())
