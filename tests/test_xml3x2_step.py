import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CT6 = ROOT / "windows/tools/camera_tests/CT6_memory_read_check"
HELPER = CT6 / "helper"
sys.path.insert(0, str(CT6))
import ct6_level1_run as R  # noqa: E402
import one_session as osn  # noqa: E402
import open_gate_apply as A  # noqa: E402

DESIGN_CONTRIB = ROOT / "contrib/a7iv/xml3x2/xml3x2_v1.json"
DESIGN_MODDING = ROOT / "windows/tools/modding/designs/xml3x2_v1.json"


class Xml3x2StepA7IV(unittest.TestCase):
    def test_libraries_are_present_and_pinned(self):
        self.assertIn("xml3x2_v1", R.DESIGN_LIBS)
        for lvl, step in ((36, A.XML3X2_CHECK), (37, A.XML3X2), (38, A.XML3X2_PB)):
            name, sha = R.DESIGN_LIBS["xml3x2_v1"][lvl]
            self.assertEqual(step[0], lvl)
            self.assertEqual(step[1], "xml3x2_v1")
            self.assertEqual(step[2], sha)
            self.assertEqual(hashlib.sha256((HELPER / name).read_bytes()).hexdigest(), sha)

    def test_design_jsons_match_and_do_not_overlap_ogfile_in_libmpr(self):
        c_text = DESIGN_CONTRIB.read_text(encoding="utf8")
        m_text = DESIGN_MODDING.read_text(encoding="utf8")
        self.assertEqual(c_text, m_text)
        d = json.loads(c_text)
        spans = [(int(p["file_off"], 16), len(p["old"]) // 2) for p in d["patches"]]
        designs_dir = ROOT / "windows/tools/modding/designs"
        for f in sorted(designs_dir.glob("ogfile*.json")):
            for p in json.loads(f.read_text(encoding="utf8")).get("patches", []):
                if p.get("binary") == "libmpr.so":
                    a, n = int(p["file_off"], 16), len(p["old"]) // 2
                    self.assertFalse(any(a < s + m and s < a + n for s, m in spans), "%s overlaps at %#x" % (f.name, a))

    def test_level36_verdict_judge(self):
        ad = osn.DesignAdapter(R, None)
        for v, want in (("READY", True), ("APPLIED", True), ("NOT READY", False)):
            ok, _, _ = ad.judge(A.XML3X2_CHECK, {"complete": True, "level3638": {"verdict": v}})
            self.assertEqual(ok, want)

    def test_launchers_and_kit_options(self):
        for name in ("xml3x2_apply", "xml3x2_putback"):
            self.assertTrue((ROOT / "macos" / (name + ".command")).is_file(), name)
            self.assertTrue((ROOT / "windows" / (name + ".cmd")).is_file(), name)
        ko = json.loads((ROOT / "desktop/kit_options.json").read_text(encoding="utf8"))
        self.assertIn("--xml3x2", ko["extra"])
        action_args = [tuple(a["args"]) for a in ko["actions"]]
        for want in (("--xml3x2-check",), ("--xml3x2-only",), ("--xml3x2-putback",)):
            self.assertIn(want, action_args)

    def test_source_and_emulation_log_present(self):
        base = ROOT / "contrib/a7iv/xml3x2"
        for name in ("build_xml3x2.py", "xml3x2_v1.json", "emulation_result_xml3x2.txt", "README.md"):
            self.assertTrue((base / name).is_file(), name)

    def test_cli_selftest_and_dry_run(self):
        for argv in (
            ["--xml3x2-check", "--dry-run"],
            ["--xml3x2-only", "--selftest"],
            ["--xml3x2-putback", "--selftest"],
            ["--ntsc", "--nr-on", "--no-ddx-fix", "--xml3x2", "--dry-run"],
            ["--real57", "--pal", "--nr-on", "--no-ddx-fix", "--xml3x2", "--dry-run"],
        ):
            r = subprocess.run([sys.executable, "-I", "-B", str(CT6 / "open_gate_apply.py")] + argv, capture_output=True, text=True, encoding="utf8", errors="replace")
            self.assertEqual(r.returncode, 0, "%s failed:\n%s\n%s" % (argv, r.stdout, r.stderr))

    def test_standalone_accepts_firmware_and_yes_flags(self):
        from unittest import mock

        for mode, argv, want_step in (
            ("check", ["--xml3x2-check", "--firmware", "6.02"], A.XML3X2_CHECK),
            ("apply", ["--xml3x2-only", "--firmware", "6.02", "-y"], A.XML3X2),
            ("putback", ["--xml3x2-putback", "--firmware=6.02", "--yes"], A.XML3X2_PB),
        ):
            with mock.patch.object(A, "one_session_apply") as osa, \
                    mock.patch("builtins.input", side_effect=AssertionError("unexpected input() prompt")):
                A.xml3x2_standalone(mode, argv)
            osa.assert_called_once()
            self.assertEqual(osa.call_args[0][0], [want_step])
            self.assertEqual(osa.call_args[0][1], "6.02")

        with mock.patch.object(A, "one_session_apply") as osa:
            with self.assertRaises(SystemExit):
                A.xml3x2_standalone("apply", ["--xml3x2-only", "--firmware", "6.01", "-y"])
            osa.assert_not_called()

        with mock.patch.object(A, "one_session_apply") as osa, \
                mock.patch("builtins.input", return_value="no"):
            with self.assertRaises(SystemExit):
                A.xml3x2_standalone("apply", ["--xml3x2-only", "--firmware", "6.02"])
            osa.assert_not_called()


if __name__ == "__main__":
    unittest.main()
