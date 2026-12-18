"""
Checks the colors a page actually uses (from the *_styles.json files ux_capture.py writes) against a
brand palette, so the design-consistency lens works from measurements instead of eyeballing.

Usage:
    python ux_palette.py STYLES.json [STYLES.json ...] [--palette PATH] [--near 6] [--far 15]

The palette defaults to references/color-palette.md in this skill. Every row of its markdown tables that
has a `#rrggbb` code is read, so that file stays the single source: update it, not this script.

For each color category present (textColor, background, borderColor), each distinct color is classified:
  on-palette   within --near (CIE76 delta-E, default 6) of a brand color
  near         within --far (default 15): probably meant to be a brand color, drifted
  off-palette  further than that from every brand color
  neutral      a true gray (r, g, b within 8 of each other) - counted, not judged: the brand palette
               has few grays, so this reports how many there are instead of flagging each
  (transparent colors are skipped)
Output is sorted by use count so the biggest offenders come first, and ends with a one-line summary
per category. A color's pairing (text on background) is NOT checked here; use the axe contrast data.
"""

import argparse
import json
import math
import re
import sys
from pathlib import Path

DEFAULT_PALETTE = Path(__file__).resolve().parent.parent / "references" / "color-palette.md"  # user-created; see color-palette.example.md
CATEGORIES = ("textColor", "background", "borderColor")


def parse_rgb(s):
    m = re.match(r"rgba?\(\s*(\d+)[ ,]+(\d+)[ ,]+(\d+)(?:[ ,/]+([\d.]+))?\s*\)", s.strip())
    if not m:
        return None
    r, g, b = (int(m.group(i)) for i in (1, 2, 3))
    a = float(m.group(4)) if m.group(4) is not None else 1.0
    return (r, g, b), a


def to_lab(rgb):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def delta_e(a, b):
    return math.dist(to_lab(a), to_lab(b))


def load_palette(path):
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        m = re.search(r"`#([0-9a-fA-F]{6})`", line)
        if not m:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        name = cells[0].replace("`", "") if cells else m.group(1)
        if name == "HEX":
            name = "Core brand color"
        h = m.group(1)
        out.append((name, "#" + h.lower(), tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))))
    return out


def classify(rgb, palette, near, far):
    if max(rgb) - min(rgb) <= 8:
        return "neutral", None, None
    name, hexv, d = min(((n, h, delta_e(rgb, c)) for n, h, c in palette), key=lambda t: t[2])
    kind = "on-palette" if d <= near else "near" if d <= far else "off-palette"
    return kind, f"{name} {hexv}", d


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--palette", default=str(DEFAULT_PALETTE))
    ap.add_argument("--near", type=float, default=6.0)
    ap.add_argument("--far", type=float, default=15.0)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not Path(args.palette).is_file():
        raise SystemExit(f"palette file not found: {args.palette}\nCopy references/color-palette.example.md to references/color-palette.md and fill in your brand colors, or pass --palette PATH.")
    palette = load_palette(args.palette)
    if not palette:
        raise SystemExit(f"no `#rrggbb` colors found in {args.palette}")
    print(f"palette: {args.palette} ({len(palette)} colors)")
    for fp in args.files:
        data = json.loads(Path(fp).read_text(encoding="utf-8"))
        print(f"\n== {fp}")
        for cat in CATEGORIES:
            vals = data.get("values", {}).get(cat)
            if not vals:
                continue
            tally = {"on-palette": 0, "near": 0, "off-palette": 0, "neutral": 0}
            rows = []
            for v in sorted(vals, key=lambda v: -v["count"]):
                p = parse_rgb(v["value"])
                if not p or p[1] == 0:
                    continue
                kind, nearest, d = classify(p[0], palette, args.near, args.far)
                tally[kind] += 1
                if kind in ("near", "off-palette"):
                    rows.append(f"  {kind:11} {v['value']:22} x{v['count']:<4} nearest: {nearest} (dE {d:.1f})")
            print(f"{cat}: {tally['on-palette']} on-palette, {tally['near']} near, "
                  f"{tally['off-palette']} off-palette, {tally['neutral']} neutral grays")
            for r in rows:
                print(r)
    print("\nNote: browser defaults and third-party widgets add legitimate off-palette values; judge the "
          "ones with high counts, and confirm where each appears in the screenshots.")


if __name__ == "__main__":
    main()
