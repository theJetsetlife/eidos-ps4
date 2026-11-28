"""Exercise the boot-test verdicts without game data or real user files."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--cmake", required=True)
parser.add_argument("--ctest", required=True)
parser.add_argument("--boot", required=True)
parser.add_argument("--skip-regex", required=True)
args, rest = parser.parse_known_args()


class BootHarness(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="eidos-boot-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.data = self.root / "data"
        (self.data / "a").mkdir(parents=True)
        (self.root / "arm9_dec.bin").write_bytes(b"\0")
        self.env = os.environ.copy()
        self.env["EIDOS_TEST_ALLOWED_ROOT"] = self.root.as_posix()
        for name in ("EIDOS_HOME", "EIDOS_USER_DIR", "BW_SAVE_DIR", "EIDOS_SETTINGS", "EIDOS_MODS_DIR"):
            self.env[name] = "/inherited-user-data-must-not-be-used"

    def run_boot(self, harness, mode, *options):
        self.env["EIDOS_TEST_BOOT_MODE"] = mode
        return subprocess.run(
            [args.cmake, f"-DBOOT={args.boot}", f"-DDATA={self.data.as_posix()}",
             "-DFRAMES=1", *options, "-P", str(HERE / harness)],
            cwd=self.root, env=self.env, text=True, capture_output=True, timeout=30,
        )

    def test_scenario_requires_clean_exit_and_expected_state(self):
        for mode, expected in (("ok", True), ("error_after", False),
                               ("panic", False), ("missing", False),
                               ("wrong_overlay", False), ("skip_marker_error", False),
                               ("ubsan", False)):
            with self.subTest(mode=mode):
                result = self.run_boot("boot_scenario.cmake", mode, "-DNAME=audit",
                                       "-DRESIDENT_HAS=93",
                                       "-DENV=EIDOS_HOME=/unsafe;EIDOS_USER_DIR=/unsafe")
                self.assertEqual(result.returncode == 0, expected, result.stdout + result.stderr)

    def test_lp64_diagnostic_must_run_to_completion(self):
        for mode, expected in (("ok", True), ("identity", True),
                               ("error_after", False), ("panic", False),
                               ("missing", False), ("refusal", False), ("ubsan", False)):
            with self.subTest(mode=mode):
                result = self.run_boot("boot_run.cmake", mode, "-DLP64=1")
                self.assertEqual(result.returncode == 0, expected, result.stdout + result.stderr)

    def test_expected_stop_requires_a_nonzero_exit(self):
        for mode, expected in (("known_stop_zero", False), ("known_stop_error", True)):
            with self.subTest(mode=mode):
                result = self.run_boot("boot_run.cmake", mode, "-DLP64=0", "-DMIN_FRAMES=1",
                                       "-DKNOWN_STOP=PANIC in boot stub reached")
                self.assertEqual(result.returncode == 0, expected, result.stdout + result.stderr)

    def test_no_data_is_explicitly_skipped(self):
        result = self.run_boot("boot_scenario.cmake", "ok", "-DDATA=/nonexistent/eidos-test-data")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("SKIPPED: no game data", result.stdout + result.stderr)

    def test_missing_audio_checker_is_a_failure(self):
        result = self.run_boot("boot_scenario.cmake", "ok", "-DNAME=audit",
                               "-DAUDIO_AFTER=0", "-DAUDIO_MIN_RMS=64",
                               f"-DPYTHON={self.root / 'missing-python'}")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("audio check failed", result.stdout + result.stderr)

    def test_partial_boot_extract_fails(self):
        arm9 = self.root / "arm9_dec.bin"
        for contents in (None, b""):
            arm9.unlink(missing_ok=True)
            if contents is not None:
                arm9.write_bytes(contents)
            for harness in ("boot_run.cmake", "boot_scenario.cmake"):
                with self.subTest(contents=contents, harness=harness):
                    result = self.run_boot(harness, "ok", "-DLP64=1")
                    self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertNotIn("SKIPPED:", result.stdout + result.stderr)

    def test_ctest_skip_does_not_mask_a_failed_child(self):
        def ctest(mode, data):
            self.env["EIDOS_TEST_BOOT_MODE"] = mode
            command = [args.cmake, f"-DBOOT={args.boot}", f"-DDATA={data}",
                       "-DNAME=audit", "-DFRAMES=1", "-P", str(HERE / "boot_scenario.cmake")]
            quoted = " ".join(f"[=[{part}]=]" for part in command)
            (self.root / "CTestTestfile.cmake").write_text(
                f"add_test(audit {quoted})\n"
                f"set_tests_properties(audit PROPERTIES SKIP_REGULAR_EXPRESSION [=[{args.skip_regex}]=])\n"
            )
            return subprocess.run([args.ctest, "--test-dir", str(self.root), "--output-on-failure"],
                                  cwd=self.root, env=self.env, text=True, capture_output=True, timeout=30)

        result = ctest("skip_marker_error", self.data.as_posix())
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("***Skipped", result.stdout + result.stderr)
        result = ctest("ok", (self.root / "absent" / "data").as_posix())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("***Skipped", result.stdout + result.stderr)

    def test_name_cursor_skip_cannot_mask_a_failed_boot(self):
        self.env["TMPDIR"] = str(self.root)
        command = [sys.executable, str(HERE / "boot_name_cursor.py"),
                   "--boot", args.boot, "--data", str(self.data)]

        # Check each preflight verdict before any executable can run.
        missing = subprocess.run([*command[:-1], str(self.root / "absent" / "data")],
                                 env=self.env, text=True, capture_output=True, timeout=30)
        self.assertEqual(missing.returncode, 77, missing.stdout + missing.stderr)
        for contents in (None, b"truncated", b"\0" * 16):
            if contents is not None:
                (self.root / "header.bin").write_bytes(contents)
            broken = subprocess.run(command, env=self.env, text=True, capture_output=True, timeout=30)
            self.assertNotIn(broken.returncode, (0, 77), broken.stdout + broken.stderr)

        (self.root / "header.bin").write_bytes(b"\0" * 12 + b"IRBO")
        skipped = subprocess.run(command, cwd=self.root, env=self.env, text=True,
                                 capture_output=True, timeout=30)
        self.assertEqual(skipped.returncode, 77, skipped.stdout + skipped.stderr)

        # A known White cartridge with a failed or incomplete child is a
        # failure, even if the child writes a skip-like diagnostic.
        (self.root / "header.bin").write_bytes(b"\0" * 12 + b"IRAO")
        for mode, message in (("error_after", "game run failed (exit 42)"),
                              ("missing", "game run failed (exit 0)"),
                              ("skip_marker_error", "game run failed (exit 42)"),
                              ("asan", "game run failed (exit 0)"),
                              ("ubsan", "game run failed (exit 0)"),
                              ("wrong_cart", "game run reported an unexpected cartridge"),
                              ("ok", "eidos_boot_frame3190.png")):
            with self.subTest(mode=mode):
                self.env["EIDOS_TEST_BOOT_MODE"] = mode
                result = subprocess.run(command, cwd=self.root, env=self.env, text=True,
                                        capture_output=True, timeout=30)
                self.assertNotIn(result.returncode, (0, 77), result.stdout + result.stderr)
                self.assertIn(message, result.stderr)


if __name__ == "__main__":
    unittest.main(argv=[__file__, *rest])
