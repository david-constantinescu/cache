"""Draws the default HeapOS wallpaper: soft layered hills tinted with the accent colour.

Standard library only, no display needed. Used at build time (modules/theme.nix) and at run
time when the accent changes, so it must stay a single self-contained file.

    python3 wallpaper.py --out DIR --accent '#7DDB3B' [--mode dark|light]
"""
import argparse
import math
import os
import struct
import sys
import zlib

WIDTH, HEIGHT = 1280, 800
DEFAULT_ACCENT = "#7ddb3b"

# top and bottom of the background gradient
_BASE = {
    "dark": ((11, 14, 13), (20, 26, 23)),
    "light": ((241, 244, 241), (222, 230, 223)),
}
# (strength of the glow, strength of each hill from back to front) as a share of the accent
_TINT = {
    "dark": (0.17, (0.09, 0.14, 0.21)),
    "light": (0.30, (0.22, 0.36, 0.52)),
}
# (height as a share of the screen, wave size, waves across the screen, phase)
_HILLS = ((0.60, 0.055, 0.9, 0.10), (0.71, 0.045, 1.3, 0.55), (0.83, 0.038, 1.1, 0.90))


def file_name(accent, mode):
    return "default-%s-%s.png" % (accent.lstrip("#").lower(), mode)


def _rgb(color):
    text = color.lstrip("#")
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))


def _png(path, width, height, rows):
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + row for row in rows)
    with open(path, "wb") as handle:
        handle.write(b"\x89PNG\r\n\x1a\n")
        handle.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)))
        handle.write(chunk(b"IDAT", zlib.compress(raw, 6)))
        handle.write(chunk(b"IEND", b""))


def render_rows(accent, mode="dark", width=WIDTH, height=HEIGHT):
    """One bytes object of RGB triples per line of the picture."""
    mode = mode if mode in _BASE else "dark"
    accent_rgb = _rgb(accent)
    top, bottom = _BASE[mode]
    glow_strength, hill_strengths = _TINT[mode]
    peak = max(glow_strength, *hill_strengths)
    scale = 255.0 / peak

    radius = 0.62 * width
    glow_x, glow_y = 0.76 * width, 0.14 * height
    dx2 = [(x - glow_x) ** 2 / radius ** 2 for x in range(width)]

    hills = []
    for (level, size, waves, phase), strength in zip(_HILLS, hill_strengths):
        edge = []
        for x in range(width):
            u = x / width
            edge.append(height * (level
                                  + size * math.sin(2 * math.pi * (waves * u + phase))
                                  + size * 0.4 * math.sin(2 * math.pi * (waves * 2.3 * u + phase * 1.7))))
        hills.append((edge, min(edge), strength))

    rows = []
    fade = 0.28 * height
    for y in range(height):
        share = y / max(1, height - 1)
        base = [top[i] + (bottom[i] - top[i]) * share for i in range(3)]
        # two lookup tables with different rounding hide banding in the dark gradients
        tables = []
        for offset in (0.25, 0.75):
            table = []
            for step in range(256):
                mix = step / scale
                table.append(bytes(int(base[i] + (accent_rgb[i] - base[i]) * mix + offset)
                                   for i in range(3)))
            tables.append(table)

        dy2 = (y - glow_y) ** 2 / radius ** 2
        if dy2 < 1:
            values = [glow_strength * (1 - d - dy2) ** 2 if d + dy2 < 1 else 0.0 for d in dx2]
        else:
            values = [0.0] * width

        for edge, highest, strength in hills:
            if y + 1 < highest:
                continue
            for x in range(width):
                depth = y - edge[x]
                if depth <= -0.75:
                    continue
                inside = strength * (1 - 0.45 * min(1.0, max(0.0, depth) / fade))
                cover = min(1.0, (depth + 0.75) / 1.5)
                values[x] += (inside - values[x]) * cover

        rows.append(b"".join(tables[(x ^ y) & 1][int(v * scale)] for x, v in enumerate(values)))
    return rows


def write(path, accent, mode="dark", width=WIDTH, height=HEIGHT):
    """Write the picture to path, never leaving a half-written file behind."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    partial = "%s.%d.part" % (path, os.getpid())
    try:
        _png(partial, width, height, render_rows(accent, mode, width, height))
        os.replace(partial, path)
    finally:
        if os.path.exists(partial):
            os.unlink(partial)
    return path


def main(argv):
    parser = argparse.ArgumentParser(description="Draw the default HeapOS wallpaper")
    parser.add_argument("--out", required=True, help="folder to write into")
    parser.add_argument("--accent", default=DEFAULT_ACCENT)
    parser.add_argument("--mode", choices=("dark", "light"), action="append")
    args = parser.parse_args(argv)
    accent = args.accent.strip().lower()
    try:
        if len(accent) != 7 or accent[0] != "#":
            raise ValueError
        _rgb(accent)
    except ValueError:
        print("Not a colour: %s. Using %s." % (args.accent, DEFAULT_ACCENT), file=sys.stderr)
        accent = DEFAULT_ACCENT
    for mode in args.mode or ("dark", "light"):
        write(os.path.join(args.out, file_name(accent, mode)), accent, mode)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
