#!/usr/bin/env python3
"""Exercise the original English White name screen through the host boot.

This checks specific rendered cursor positions and two entered glyphs, not
campaign progression or PS4 hardware behavior. Game data remains read-only;
settings, mods and saves live in a temporary directory.
"""

import argparse
import os
from pathlib import Path
import re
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

    # Each visible corner has two five-pixel strokes. The cursor expands
    # slightly during its animation at the sampled frames.
    def brackets(image, left, top, right, bottom):
        for x, dx in ((left, 1), (right, -1)):
            for y, dy in ((top, 1), (bottom, -1)):
                for i in range(5):
                    if image(x + i * dx, y) <= 520 or image(x, y + i * dy) <= 520:
                        return False
        return True

    key_a, key_b, key_l = (23, 232, 40, 255), (38, 231, 57, 256), (38, 255, 57, 280)
    require(brackets(before, *key_a) and not brackets(right, *key_a),
            "selection brackets did not leave A")
    require(brackets(right, *key_b) and not brackets(down, *key_b),
            "selection brackets did not visit B")
    require(brackets(down, *key_l), "selection brackets did not reach L")

    # Compare the entire underscore with its blink-off frame. Only the
    # active slot should brighten when a character is inserted.
    for image, blink_off, active in ((before, right, 0), (entered_b, down, 1),
                                     (entered_l, down, 2)):
        for slot in range(3):
            left = 79 + 14 * slot
            require(all((image(x, 222) > blink_off(x, 222) + 50) == (slot == active)
                        for x in range(left, left + 14)),
                    f"text cursor did not occupy slot {active + 1} exclusively")

    def glyph(image, x):
        return tuple("".join("#" if image(x + dx, 210 + dy) > 500 else "."
                             for dx in range(5)) for dy in range(10))

    letter_b = ("####.", "#...#", "#...#", "#...#", "####.",
                "#...#", "#...#", "#...#", "#...#", "####.")
    letter_l = ("#....",) * 9 + ("#####",)
    blank = (".....",) * 10
    for frame, name in zip((before, right, entered_b, down, entered_l),
                           ((blank, blank), (blank, blank), (letter_b, blank),
                            (letter_b, blank), (letter_b, letter_l))):
        require((glyph(frame, 83), glyph(frame, 97)) == name,
                "scripted input did not take the name from empty to B to BL")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--boot", required=True)
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    tree = args.data / "a"
    arm9 = args.data.parent / "arm9_dec.bin"
    header = args.data.parent / "header.bin"
    if not any(path.exists() for path in (tree, arm9, header)):
        print("SKIPPED: game data and ARM9 image are required")
        return 77
    if not tree.is_dir() or not arm9.is_file() or not arm9.stat().st_size:
        raise ValueError(f"incomplete game extraction at {args.data}")
    with header.open("rb") as src:
        src.seek(12)
        code = src.read(4)
    if not re.fullmatch(rb"[A-Z0-9]{4}", code):  # bw_rom_peek_code
        raise ValueError(f"invalid cartridge code in {header}")
    if code != b"IRAO":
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
                    ("CRASH:", "PANIC", "WATCHDOG:", "AddressSanitizer",
                     "UndefinedBehaviorSanitizer", "runtime error:"))):
            raise RuntimeError(f"game run failed (exit {run.returncode}):\n{run.stdout}")
        if "Pokemon White (IRAO)" not in run.stdout:
            raise RuntimeError(f"game run reported an unexpected cartridge:\n{run.stdout}")
        check_frames(work)
    print("PASS: host naming cursors moved and scripted input entered BL")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
