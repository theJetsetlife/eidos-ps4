#!/usr/bin/env python3
"""Compile and run the real LP64 ov093 factor/dispatcher path on the host."""

from __future__ import annotations

import argparse
import os
import pathlib
import shlex
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(args: list[str], *, cwd: pathlib.Path, expect: int = 0) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(args, cwd=cwd, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT)
    if result.returncode != expect:
        raise RuntimeError(
            f"command returned {result.returncode}, expected {expect}: "
            f"{shlex.join(args)}\n{result.stdout}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--build-dir", required=True, type=pathlib.Path)
    parser.add_argument("--aletheia-root", required=True, type=pathlib.Path)
    parser.add_argument("--cc", default=os.environ.get("CC", "cc"))
    options = parser.parse_args()

    build = options.build_dir.resolve()
    aletheia = options.aletheia_root.resolve()
    boot = build / "ovl" / "boot"
    includes = boot / "include"
    game_tu = includes / "tu" / "src_game_ov093_btl_event.h"
    patch_tu = includes / "tu" / "port_ov_patch_ov093_btl_event.h"
    cut_list = includes / "tu" / "src_game_ov093_btl_event.cut"
    gamespell = build / "gamespell.h"
    original = aletheia / "src" / "game" / "ov093" / "btl_event.c"
    if not all(p.is_file() for p in (game_tu, patch_tu, cut_list, gamespell,
                                     original, includes / "ov093.h")):
        raise RuntimeError("build directory lacks generated ov093 headers/cut list")

    with tempfile.TemporaryDirectory(prefix="eidos-btl-event-lp64-") as tmp:
        work = pathlib.Path(tmp)
        game = work / "btl_event.c"
        patch = work / "patch_ov093_btl_event.c"
        harness = ROOT / "tests" / "test_btl_event_lp64.c"
        common = [
            options.cc, "-std=c99", "-O1", "-ffunction-sections",
            "-fdata-sections", "-Wno-unused-parameter", "-Wno-unused-variable",
            "-Wno-unused-function", "-Wno-unused-but-set-variable",
            "-I", str(ROOT / "stubs" / "ov"), "-I", str(ROOT / "sdk"),
            "-I", str(aletheia / "src"),
            "-I", str(aletheia / "src" / "game" / "ov093"),
            "-I", str(aletheia / "src" / "game" / "ov088"),
            "-include", str(gamespell),
        ]
        run([sys.executable, str(ROOT / "tools" / "dsaddr.py"), str(original),
             "-o", str(game), "--name", str(original), "--pointer-width", "8",
             "--cut-asm", "--cut-list", str(cut_list), "--cut-decls"], cwd=work)
        run([sys.executable, str(ROOT / "tools" / "dsaddr.py"),
             str(ROOT / "stubs" / "ov" / "patch_ov093_btl_event.c"),
             "-o", str(patch), "--pointer-width", "8"], cwd=work)

        game_obj, patch_obj, test_obj = (work / name for name in
                                         ("game.o", "patch.o", "test.o"))
        run(common + ["-include", str(game_tu), "-c", str(game), "-o",
                      str(game_obj)], cwd=work)
        run(common + ["-include", str(patch_tu), "-c", str(patch), "-o",
                      str(patch_obj)], cwd=work)
        run(common + ["-include", str(game_tu), "-c", str(harness), "-o",
                      str(test_obj)], cwd=work)
        binary = work / "test_btl_event_lp64"
        run([options.cc, str(game_obj), str(patch_obj), str(test_obj),
             "-Wl,--gc-sections", "-o", str(binary)], cwd=work)
        run([str(binary)], cwd=work)

        # Restore the former private-object output. The positive dispatcher
        # must fail to link against that mutant rather than silently using DS
        # globals with native LP64 layout.
        mutant = work / "btl_event_mutant.c"
        text = game.read_text(encoding="utf-8")
        replacements = (
            ("struct BtlEventFactorList bw_native_ov093_gBtlEventFactorList;\n"
             "#define gBtlEventFactorList bw_native_ov093_gBtlEventFactorList",
             "static struct BtlEventFactorList gBtlEventFactorList;"),
            ("struct BtlEventVarStack bw_native_ov093_gBtlEventVarStack;\n"
             "#define gBtlEventVarStack bw_native_ov093_gBtlEventVarStack",
             "static struct BtlEventVarStack gBtlEventVarStack;"),
        )
        for before, after in replacements:
            if before not in text:
                raise RuntimeError("mutant source anchor is missing")
            text = text.replace(before, after, 1)
        mutant.write_text(text, encoding="utf-8")
        mutant_obj = work / "mutant.o"
        run(common + ["-include", str(game_tu), "-c", str(mutant), "-o",
                      str(mutant_obj)], cwd=work)
        failed = run([options.cc, str(mutant_obj), str(patch_obj), str(test_obj),
                      "-Wl,--gc-sections", "-o", str(work / "mutant")],
                     cwd=work, expect=1)
        if "bw_native_ov093_gBtlEventFactorList" not in failed.stdout:
            raise RuntimeError("private-storage mutant failed for an unexpected reason")

    print("test_btl_event_lp64: dispatch, MultiplyVar, and private-storage mutant passed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as error:
        print(f"test_btl_event_lp64: {error}", file=sys.stderr)
        raise SystemExit(1)
