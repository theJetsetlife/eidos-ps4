#!/usr/bin/env python3
"""
test_ps4_rules.py -- source rules each learned on a real PS4 against the
SDK 12.508 reference, so none comes back.

    python tests/ps4/test_ps4_rules.py

Reads the PS4 sources only; needs no SDK and no game data.  Each test names
the SDK page the rule comes from and the symptom the console showed.
"""

import os
import re
import sys
import shutil
import subprocess
import tempfile
from pathlib import Path
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.dont_write_bytecode = True


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def ps4_sources():
    """Every source compiled for the Orbis build, by path."""
    out = []
    for rel in ("engine/platform/ps4", "install", "sdk"):
        base = os.path.join(ROOT, rel)
        for name in sorted(os.listdir(base)):
            if rel != "engine/platform/ps4" and "ps4" not in name \
                    and name not in ("fsutil.c", "save.c"):
                continue
            if name.endswith((".c", ".cpp", ".h")):
                out.append(os.path.join(rel, name))
    out.append("demo/eidos_boot.c")
    return out


class DependencySelection(unittest.TestCase):
    def test_recheck_rejects_changes_after_configuration(self):
        cmake, git = shutil.which("cmake"), shutil.which("git")
        if not cmake or not git:
            self.skipTest("CMake and Git are required for dependency execution")
        with tempfile.TemporaryDirectory(prefix="eidos-pin-test-") as tmp:
            root = Path(tmp)
            def run(*args):
                return subprocess.run(args, cwd=root, text=True, capture_output=True)
            self.assertEqual(run(git, "init", "-q").returncode, 0)
            (root / "source.c").write_text("original\n")
            self.assertEqual(run(git, "add", "source.c").returncode, 0)
            self.assertEqual(run(git, "-c", "user.name=fixture", "-c",
                                 "user.email=fixture@example.invalid", "commit",
                                 "-qm", "fixture").returncode, 0)
            revision = run(git, "rev-parse", "HEAD").stdout.strip()
            source = read("cmake/aletheia_pin.cmake")
            pin = re.search(r'set\(EIDOS_ALETHEIA_PIN "([0-9a-f]+)"\)', source).group(1)
            # The isolated Git repository represents a dependency pin.
            script = root / "guard.cmake"
            script.write_text(source.replace(pin, revision))
            # Ignore the fixture script while checking the committed source.
            (root / ".git/info/exclude").write_text("guard.cmake\n")
            command = (cmake, "-DPS4=ON", f"-DALETHEIA_ROOT={root}", "-P", str(script))
            clean = run(*command)
            self.assertEqual(clean.returncode, 0, clean.stderr)
            (root / "source.c").write_text("modified after configuration\n")
            dirty = run(*command)
            self.assertNotEqual(dirty.returncode, 0, dirty.stdout + dirty.stderr)
            (root / "source.c").write_text("original\n")
            (root / "new-header.h").write_text("untracked input\n")
            self.assertNotEqual(run(*command).returncode, 0)
            (root / "new-header.h").unlink()
            script.write_text(source.replace(pin, "0" * 40))
            self.assertNotEqual(run(*command).returncode, 0)
            override = run(cmake, "-DPS4=ON", f"-DALETHEIA_ROOT={root}",
                           "-DEIDOS_PS4_ALLOW_UNVERIFIED_ALETHEIA=ON", "-P", str(script))
            self.assertEqual(override.returncode, 0, override.stderr)
            self.assertIn("explicitly bypassed", override.stderr)


class SaveData(unittest.TestCase):
    def test_directory_names_use_only_the_allowed_characters(self):
        # SceSaveDataDirName: "a" to "z", "A" to "Z", "0" to "9", "-", "."
        # and "@" only; "_" is refused.  An underscore name made
        # sceSaveDataMount2 return SCE_SAVE_DATA_ERROR_PARAMETER (0x809f0000).
        src = read("engine/platform/ps4/save_ps4.c")
        names = re.findall(r'#define EIDOS_PS4_(?:SAVE|DATA)_DIRECTORY "([^"]*)"', src)
        self.assertEqual(len(names), 2, names)
        for name in names:
            self.assertRegex(name, r"^[A-Za-z0-9.@-]+$")
            self.assertLess(len(name), 32)
            self.assertFalse(name.startswith("sce_"))

    def test_blocks_are_within_the_documented_range(self):
        src = read("engine/platform/ps4/save_ps4.c")
        m = re.search(r"#define EIDOS_PS4_SAVE_BLOCKS (\d+)u", src)
        self.assertIsNotNone(m)
        self.assertGreaterEqual(int(m.group(1)), 96)      # SCE_SAVE_DATA_BLOCKS_MIN2
        self.assertLessEqual(int(m.group(1)), 32768)      # SCE_SAVE_DATA_BLOCKS_MAX


class Exit(unittest.TestCase):
    def test_no_loadexec_exit(self):
        # sceSystemServiceLoadExec takes only a program under /app0/; it is
        # no way to quit.
        for rel in ps4_sources():
            self.assertNotIn('sceSystemServiceLoadExec("exit"', read(rel), rel)

    def test_every_ps4_exit_of_main_is_status_zero(self):
        # The system reports a non-zero exit status as an application crash
        # (core dump and error screen).  main()'s PS4 paths end in
        # boot_ps4_exit(), which logs the status and exits with 0.
        src = read("demo/eidos_boot.c")
        body = re.search(r"static void boot_ps4_exit\(int status\)\s*\{(.*?)\n\}", src, re.S)
        self.assertIsNotNone(body)
        self.assertIn("exit(0)", body.group(1))
        self.assertIn("eidos_ps4_log_finish(status)", body.group(1))
        # the three PS4 exits of main() (unsupported option, failed setup,
        # the end of the run) leave through it
        self.assertEqual(src.count("boot_ps4_exit("), 5, "definition + 4 uses")
        self.assertNotRegex(src, r"boot_ps4_services_stop\(\);\s*return [0-9]")
        self.assertNotRegex(src, r"boot_ps4_services_stop\(\);\s*return result;")


class Dialogs(unittest.TestCase):
    def test_dialog_waits_do_not_end_on_running_alone(self):
        # The dialog is another process: its status is NONE until it starts,
        # then INITIALIZED, RUNNING, FINISHED.  A loop "while status ==
        # RUNNING" ended at once and the app left under its dialog.
        for rel in ("demo/eidos_boot.c", "install/picker_ps4.c"):
            src = read(rel)
            self.assertNotRegex(
                src, r"while \(sceMsgDialogUpdateStatus\(\) == SCE_COMMON_DIALOG_STATUS_RUNNING\)", rel)
            self.assertIn("SCE_COMMON_DIALOG_STATUS_FINISHED", src, rel)

    def test_splash_is_hidden_before_any_dialog(self):
        # sce_sys/pic1.png stays over the application, dialogs included,
        # until sceSystemServiceHideSplashScreen().
        src = read("demo/eidos_boot.c")
        self.assertIn("sceSystemServiceHideSplashScreen()", src)
        self.assertLess(src.index("sceSystemServiceHideSplashScreen()"),
                        src.index("boot_ps4_storage_start();"))

    def test_rom_prompt_is_one_button(self):
        # A Yes/No pair moves a cursor: the confirm button could answer No.
        src = read("install/picker_ps4.c")
        self.assertIn("SCE_MSG_DIALOG_BUTTON_TYPE_OK", src)
        self.assertNotIn("SCE_MSG_DIALOG_BUTTON_TYPE_YESNO", src)


class Audio(unittest.TestCase):
    def test_main_port_is_opened_for_the_system_user(self):
        src = read("engine/platform/ps4/audio_ps4.c")
        first = src.index("sceAudioOutOpen(")
        self.assertIn("SCE_USER_SERVICE_USER_ID_SYSTEM", src[first:first + 120])


class Memory(unittest.TestCase):
    def test_libc_heap_is_not_left_at_its_default_cap(self):
        # The default cap made the ROM import fail with "out of memory".
        src = read("demo/eidos_boot.c")
        self.assertRegex(src, r"size_t sceLibcHeapSize\s*=\s*SCE_LIBC_HEAP_SIZE_EXTENDED_ALLOC_NO_LIMIT")
        self.assertRegex(src, r"unsigned int sceLibcHeapExtendedAlloc\s*=\s*1")


class Diagnostics(unittest.TestCase):
    def test_frame_timing_is_logged_on_the_console(self):
        # The console has no profiler window: the per-phase frame timing goes
        # to the run log, so a slow scene can be read back without a debugger.
        src = read("demo/eidos_boot.c")
        self.assertIn("eidos_ps4_log_start(", src)
        self.assertIn("eidos_prof_enable(600u)", src)
        self.assertLess(src.index("eidos_ps4_log_start("), src.index("eidos_prof_enable(600u)"))


class GpuDepth(unittest.TestCase):
    def test_clip_depth_is_not_converted_twice(self):
        # SDK helpers.h: Direct3D-style clip depth uses viewport zScale=1,
        # zOffset=0. Both PSSL vertex shaders already convert [-w,w] to [0,w].
        gpu = read("engine/platform/ps4/video_ps4.cpp")
        game = gpu.split('extern "C" int eidos_ps4_video_record_game_frame(', 1)[1]
        game = game.split('extern "C" int eidos_ps4_video_present(', 1)[0]
        flat = gpu.split('static int draw_snapshot_flat_commands(', 1)[1]
        flat = flat.split('extern "C" int eidos_ps4_video_draw_snapshot_flat(', 1)[0]
        self.assertRegex(game, r'setupScreenViewport\(0,\s*0,\s*width,\s*height,\s*1\.0f,\s*0\.0f\)')
        self.assertRegex(flat, r'setupScreenViewport\(240,\s*0,\s*1680,\s*1080,\s*1\.0f,\s*0\.0f\)')
        self.assertIn('0.5 * (i.pos.z + i.pos.w)', read('engine/platform/shaders/g3d.hlsl'))
        self.assertIn('0.5f * (input.clip.z + input.clip.w)', read('shaders/ps4/snapshot_flat_vs.pssl'))

    def test_snapshot_vertices_do_not_use_the_64_kib_inline_packet(self):
        # SDK gfxcontext_methods.h caps allocateFromCommandBuffer at 64 KiB.
        # Full game scenes and the diagnostic can need larger vertex data.
        gpu = read("engine/platform/ps4/video_ps4.cpp")
        game = gpu.split('extern "C" int eidos_ps4_video_record_game_frame(', 1)[1]
        game = game.split('extern "C" int eidos_ps4_video_present(', 1)[0]
        flat = gpu.split('static int draw_snapshot_flat_commands(', 1)[1]
        flat = flat.split('extern "C" int eidos_ps4_video_draw_snapshot_flat(', 1)[0]
        self.assertRegex(game, r'data\s*=.*?m_dcb\.allocateFromTheEndOfTheBuffer\s*\(')
        self.assertRegex(flat, r'vertex_data\s*=.*?m_dcb\.allocateFromTheEndOfTheBuffer\s*\(')


class NativeComposition(unittest.TestCase):
    def test_two_d_only_frames_do_not_require_a_three_d_target(self):
        gpu = read("engine/platform/ps4/video_ps4.cpp")
        upload = gpu.split("int prepare_game_2d_textures(", 1)[1]
        upload = upload.split("int snapshot_texture_layout(", 1)[0]
        self.assertIn("!frame->valid", upload)
        self.assertNotIn("!frame->l3_on", upload)

        composite = gpu.split(
            'extern "C" int eidos_ps4_video_draw_game_composite(', 1)[1]
        composite = composite.split(
            'extern "C" int eidos_ps4_video_on_resume(', 1)[0]
        self.assertIn("const bool has_game_3d = frame != nullptr && frame->l3_on", composite)
        self.assertIn("has_game_3d ? !video->game_frame_recorded : video->game_frame_recorded", composite)
        self.assertIn("nullptr, 0, has_game_3d", composite)
        self.assertIn("textures[5] = video->ds_textures[index]", composite)

    def test_boot_routes_valid_two_d_frames_without_snapshot_requirement(self):
        boot = read("demo/eidos_boot.c")
        render = boot.split("static void boot_render_ps4(", 1)[1]
        render = render.split("/* A crash, panic or watchdog report", 1)[0]
        self.assertIn("frame != NULL && frame->valid;", render)
        self.assertIn("else if (frame->l3_on && snapshot == NULL)", render)
        self.assertIn("if (frame->l3_on) {", render)

    def test_two_d_composite_initializes_program_and_keeps_constants_live(self):
        gpu = read("engine/platform/ps4/video_ps4.cpp")
        composite = gpu.split(
            'extern "C" int eidos_ps4_video_draw_game_composite(', 1)[1]
        composite = composite.split(
            'extern "C" int eidos_ps4_video_on_resume(', 1)[0]
        # A 2D-only frame does not call record_game_frame(), so it must load
        # the common program before binding g2d_ps itself.
        self.assertIn("initialize_game_program(&video->game_program)", composite)
        self.assertLess(composite.index("initialize_game_program(&video->game_program)"),
                        composite.index("video->game_program.g2d_ps"))
        # The compatibility helper resets the active context for 2D-only
        # frames. Embedded constants allocated before that reset are invalid.
        self.assertLess(composite.index("draw_ds_compatibility(video"),
                        composite.index("allocateFromCommandBuffer(\n        U_COUNT"))

    def test_deferred_cpu_fallback_precedes_compatibility_recording(self):
        boot = read("demo/eidos_boot.c")
        render = boot.split("static void boot_render_ps4(", 1)[1]
        render = render.split("/* A crash, panic or watchdog report", 1)[0]
        restore = render.index("A failed native recording or composition")
        first_compat = render.index("if (gpu_composed) {")
        self.assertLess(restore, first_compat)
        self.assertIn("g3d_hw_render_snapshot_cpu()", render[restore:first_compat])
        self.assertIn("g2d_hw_render_dsmem_adaptive(", render[restore:first_compat])


class UsbClaims(unittest.TestCase):
    def test_messages_do_not_promise_usb_logging(self):
        # The SDK documents no application access to USB storage, and the
        # console run showed none: the log is on internal storage.  The
        # messages say where it is and how to read it.
        src = read("engine/platform/ps4/log_ps4.c")
        self.assertNotIn("copied to a USB drive when one is in", src)
        self.assertIn("fetch_log.sh", src)
        self.assertTrue(os.path.exists(os.path.join(ROOT, "tools/ps4/fetch_log.sh")))
        pick = read("install/picker_ps4.c")
        self.assertIn("/data/eidos/rom/", pick)


class NotInTheSdk(unittest.TestCase):
    """Calls and headers the official SDK libc does not have (each broke the
    Orbis build or the console run once)."""

    BANNED = [
        (r'#include <signal\.h>', "no signal.h; the SDK has no signal or exception hook"),
        (r"\bsigaction\s*\(", "sigaction is not declared"),
        (r"\bdup2\s*\(", "dup2 is not declared"),
        (r"\bftello\s*\(|\bfseeko\s*\(", "no ftello/fseeko (long is 64 bits)"),
        (r"\bsceKernelDebugOutText\b", "not in the official stub libraries"),
    ]

    def test_ps4_sources_avoid_them(self):
        for rel in ps4_sources():
            src = read(rel)
            if "EIDOS_BOOT_PS4" not in src and "ps4" not in rel:
                continue
            # a comment that names a missing call is not a use of it
            code = re.sub(r"/\*.*?\*/|//[^\n]*", "", src, flags=re.S)
            for pattern, why in self.BANNED:
                self.assertNotRegex(code, pattern, "%s: %s" % (rel, why))


class Packaging(unittest.TestCase):
    def test_title_id_and_content_id_are_fixed(self):
        # The Title ID keys the save data and the update path: it must not
        # change from one package to the next.
        src = read("tools/ps4/make_game_pkg.sh")
        self.assertIn("TITLE_ID=EIDP90002", src)
        self.assertIn("LABEL=EIDOSGAME0000001", src)
        self.assertIn('eidos_ps4_log_start("EIDP90002"', read("demo/eidos_boot.c"))

    def test_verifier_refuses_rom_data_and_extra_binaries(self):
        src = read("tools/ps4/verify_fpkg.sh")
        self.assertIn("looks like ROM data", src)
        self.assertIn("unexpected binaries in the package", src)
        self.assertIn("PARAM_SFO", src)

    def test_release_target_exists(self):
        self.assertIn("eidos_ps4_release_fpkg", read("cmake/boot.cmake"))

    def test_official_package_uses_reproducible_timestamp(self):
        script = read("tools/ps4/make_pkg_official.sh")
        self.assertIn("SOURCE_DATE_EPOCH", script)
        self.assertIn('--volume_ts "$PACKAGE_DATETIME"', script)
        self.assertIn('--c_date "$PACKAGE_DATETIME"', script)
        self.assertNotIn("--c_date actual_datetime", script)

        fpkg = read("tools/ps4/make_fpkg.sh")
        self.assertIn("SOURCE_DATE_EPOCH", fpkg)
        self.assertIn('touch -d "@$PACKAGE_EPOCH"', fpkg)
        self.assertIn('<volume_ts>$PACKAGE_DATETIME</volume_ts>', fpkg)
        self.assertIn('built=$PACKAGE_ISO8601', fpkg)

    def test_gcc_only_warning_flag_is_not_passed_to_orbis_clang(self):
        for rel in ("cmake/boot.cmake", "cmake/overlays.cmake"):
            source = read(rel)
            guard = 'if(CMAKE_C_COMPILER_ID STREQUAL "GNU")'
            flag = "-Wno-builtin-declaration-mismatch"
            self.assertIn(guard, source, rel)
            guarded = source[source.index(guard):]
            self.assertIn(flag, guarded[:guarded.index("endif()")], rel)

    def test_native_variadic_abi_warning_is_a_build_error(self):
        for rel in ("cmake/boot.cmake", "cmake/overlays.cmake"):
            self.assertIn("-Werror=varargs", read(rel), rel)


if __name__ == "__main__":
    unittest.main()
