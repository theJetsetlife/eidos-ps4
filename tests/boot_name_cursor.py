#!/usr/bin/env python3
"""Exercise the original English White name screen through the host boot.

This checks specific rendered cursor positions and two entered glyphs, not
campaign progression or PS4 hardware behavior. Game data remains read-only;
settings, mods and saves live in a temporary directory.
"""

import argparse
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib


def read_boot_png(path):
    """Read the boot harness's 256x384, unfiltered RGB screenshot format."""
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(f"{path.name}: not a PNG")
    pos, chunks, header, ended = 8, [], None, False
    while pos + 12 <= len(data):
        size, kind = struct.unpack_from(">I4s", data, pos)
        end = pos + 12 + size
        if end > len(data):
            raise ValueError(f"{path.name}: truncated PNG chunk")
        payload = data[pos + 8:pos + 8 + size]
        crc, = struct.unpack_from(">I", data, pos + 8 + size)
        if zlib.crc32(kind + payload) != crc:
            raise ValueError(f"{path.name}: invalid PNG checksum")
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", payload)
        elif kind == b"IDAT":
            chunks.append(payload)
        elif kind == b"IEND":
            ended = True
            break
        pos = end
    if header != (256, 384, 8, 2, 0, 0, 0) or not chunks or not ended:
        raise ValueError(f"{path.name}: unexpected screenshot format")
    rows = zlib.decompress(b"".join(chunks))
    stride = 1 + 256 * 3
    if len(rows) != 384 * stride or any(rows[y * stride] for y in range(384)):
        raise ValueError(f"{path.name}: unexpected screenshot rows")

    def brightness(x, y):
        start = y * stride + 1 + x * 3
        return sum(rows[start:start + 3])

    return brightness


def check_frames(folder):
    frames = {frame: read_boot_png(folder / f"eidos_boot_frame{frame}.png")
              for frame in (3190, 3210, 3240, 3270, 3300)}
    before, right, entered_b, down, entered_l = (frames[n] for n in frames)

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    # White corner brackets move from A to B and then down to L. These
    # sampled outer corners lie outside the letters and key highlights.
    require(before(24, 232) > 550 and right(24, 232) < 200,
            "selection cursor did not leave the A key")
    require(right(55, 232) > before(55, 232) + 150,
            "selection cursor did not move right to B")
    require(down(55, 255) > right(55, 255) + 200,
            "selection cursor did not move down to L")

    # The underscore blinks and advances with the entered characters.
    require(before(80, 222) > right(80, 222) + 50,
            "initial text cursor was not visible")
    require(entered_b(93, 222) > down(93, 222) + 50 and
            entered_l(107, 222) > down(107, 222) + 50,
            "text cursor did not advance")

    def glyph(image, x):
        return tuple("".join("#" if image(x + dx, 210 + dy) > 500 else "."
                             for dx in range(5)) for dy in range(10))

    letter_b = ("####.", "#...#", "#...#", "#...#", "####.",
                "#...#", "#...#", "#...#", "#...#", "####.")
    letter_l = ("#....",) * 9 + ("#####",)
    require(glyph(entered_b, 83) == letter_b and glyph(entered_l, 83) == letter_b,
            "the first selected character was not B")
    require(glyph(entered_l, 97) == letter_l,
            "the second selected character was not L")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--boot", required=True)
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    if not (args.data / "a").exists() or not (args.data.parent / "arm9_dec.bin").exists():
        print("SKIPPED: game data and ARM9 image are required")
        return 77
    header = args.data.parent / "header.bin"
    if not header.is_file() or header.read_bytes()[12:16] != b"IRAO":
        print("SKIPPED: this visual scenario requires English Pokemon White (IRAO)")
        return 77

    with tempfile.TemporaryDirectory(prefix="eidos-name-cursor-") as tmp:
        work = Path(tmp)
        (work / "saves").mkdir()
        env = os.environ.copy()
        env.update(EIDOS_HOME=tmp, EIDOS_USER_DIR=tmp, BW_SAVE_DIR=str(work / "saves"),
                   EIDOS_SETTINGS=str(work / "settings.ini"), EIDOS_MODS_DIR=str(work / "mods"))
        cmd = [args.boot, "--data-root", str(args.data), "--frames", "3400",
               "--watchdog", "120", "--screenshot", "3190,3210,3240,3270,3300",
               "--screenshot-dir", tmp]
        for frame in range(400, 2831, 30):
            cmd.extend(("--press", f"A@{frame}:4"))
        for event in ("RIGHT@3200:4", "A@3230:4", "DOWN@3260:4", "A@3290:4"):
            cmd.extend(("--press", event))
        run = subprocess.run(cmd, env=env, text=True, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, timeout=300, check=False)
        if (run.returncode != 0 or "eidos_boot: ran after 3400 frames" not in run.stdout or
                any(marker in run.stdout for marker in
                    ("CRASH:", "PANIC", "WATCHDOG:", "runtime error:"))):
            raise RuntimeError(f"game run failed (exit {run.returncode}):\n{run.stdout}")
        if "Pokemon White (IRAO)" not in run.stdout:
            raise RuntimeError(f"game run reported an unexpected cartridge:\n{run.stdout}")
        check_frames(work)
    print("PASS: host naming cursors moved and scripted input entered BL")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
