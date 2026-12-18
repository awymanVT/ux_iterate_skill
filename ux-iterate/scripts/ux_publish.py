"""
Publishes a round's report images, builds the interactive report, and checks it.

The report is DATA plus a TEMPLATE: the session writes `report.json` (schema below), `build` inlines it into
`templates/report.html` to produce a single self-contained `REPORT.html` (it loads images from `img/` next to it).
Only the images a report embeds are copied into the tracked docs folder (losslessly re-compressed), never raw
captures, videos or data files.

Usage:
    python ux_publish.py copy  --local LOCAL_ROOT --docs DOCS_ROOT --round N [--top PX] [--height PX] [--left PX] [--width PX] SHOT [SHOT ...]
    python ux_publish.py build DOCS_ROOT/round_N/report.json        # writes REPORT.html beside it
    python ux_publish.py check DOCS_ROOT/round_N/report.json        # validates; exit 1 on any hard error

copy   For each SHOT, copies LOCAL_ROOT/round_N/before/<shot>.png and after/<shot>.png (and the filmstrips, if present)
       to DOCS_ROOT/round_N/img/<shot>_before.png etc., then prints a JSON "state" stub to paste into report.json
       (image paths, pixel size, an empty changes list). --top/--height/--left/--width crop the STILLS identically
       (the filmstrips are copied whole): use them to publish what is on screen, to cut a tall full-page capture above
       or below a stitch seam, or to zoom in on the area a change is about. Highlight boxes in report.json are in the
       pixels of the PUBLISHED (cropped) image. Crop before and after the same way so a box lines up in both.
build  Renders REPORT.html from report.json.
check  Hard errors (exit 1): missing image; a before/after pair with different pixel sizes; a highlight box outside the
       image; a state with no changes; a change with neither a `box` nor a `note` saying why it has none.
       Warnings: a highlight box where the before and after pixels are identical (the picture does not show that change:
       capture a better pair, or move the change to `bugs` / `no_picture`); unreferenced files in img/.

report.json schema (all keys optional except title and states/bugs/no_picture content):
{
  "title": "UX iteration: <target>, round <n>", "target": "", "round": 1, "date": "YYYY-MM-DD",
  "level": "incremental", "mode": "supervised", "team_profile": "thorough", "accent": "#0F6CBD",
  "summary": "two or three sentences", "banner": "optional note, e.g. 'fallout check not run'",
  "headline": [{"value": "20 s -> 1 s", "label": "what it measures"}],
  "states": [{
      "title": "Screen / state name", "sub": "one line of context",
      "before": "img/<shot>_before.png", "after": "img/<shot>_after.png", "size": [w, h],
      "motion": {"before": "img/<shot>_filmstrip_before.png", "after": "img/<shot>_filmstrip_after.png"},
      "changes": [{"id": "F-001", "title": "short, plain", "what": "what to look for", "why": "the reason",
                   "box": [x, y, w, h], "note": "required when box is null: why it is not in the picture"}] }],
  "no_picture": [{"id", "title", "what", "why"}],      # visible UI changes with no usable pair
  "bugs": [{"id", "title", "what", "why"}],            # defects/behavior fixes: no highlight, no picture
  "unchanged": ["shot", ...], "measured": ["..."], "checks": ["..."],
  "rejected": [{"id", "title", "why"}], "not_acted": [{"id", "title", "status", "why"}],
  "questions": ["..."], "working": ["..."], "run_summary": ["..."],   # run_summary: last round of a multi-round run
  "team": [{"role", "agents", "model", "job"}], "team_note": "lenses skipped and why; unavailable models"
}
"""

import argparse
import json
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "report.html"


def open_img(p):
    from PIL import Image
    return Image.open(p).convert("RGB")


def save_png(im, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, optimize=True)


def do_copy(args):
    local, docs = Path(args.local), Path(args.docs)
    rdir = docs / f"round_{args.round}"
    img = rdir / "img"
    for shot in args.shots:
        got, size = {}, None
        for phase in ("before", "after"):
            for kind, suffix in (("still", ""), ("motion", "_filmstrip")):
                src = local / f"round_{args.round}" / phase / f"{shot}{suffix}.png"
                if not src.exists():
                    continue
                name = f"{shot}{suffix}_{phase}.png"
                im = open_img(src)
                if kind == "still" and any(v is not None for v in (args.top, args.height, args.left, args.width)):
                    l, t = args.left or 0, args.top or 0
                    w = min(args.width or im.width - l, im.width - l)
                    h = min(args.height or im.height - t, im.height - t)
                    im = im.crop((l, t, l + w, t + h))
                save_png(im, img / name)
                got[(kind, phase)] = f"img/{name}"
                if kind == "still":
                    size = list(im.size)
        b, a = got.get(("still", "before")), got.get(("still", "after"))
        if not (b or a):
            print(f"WARNING: no before/after images found for shot '{shot}' in {local / f'round_{args.round}'}", file=sys.stderr)
            continue
        stub = {"title": shot, "sub": "", "before": b, "after": a, "size": size, "changes": []}
        mb, ma = got.get(("motion", "before")), got.get(("motion", "after"))
        if mb or ma:
            stub["motion"] = {"before": mb, "after": ma}
        print(json.dumps({k: v for k, v in stub.items() if v is not None}, indent=2))
    total = sum(p.stat().st_size for p in img.glob("*.png")) if img.exists() else 0
    print(f"<!-- {img}: {total / 1024:.0f} KB total -->", file=sys.stderr)


def do_build(args):
    rpath = Path(args.report)
    data = json.loads(rpath.read_text(encoding="utf-8"))
    html = TEMPLATE.read_text(encoding="utf-8")
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    out = rpath.with_name("REPORT.html")
    out.write_text(html.replace("/*__REPORT_DATA__*/null", blob), encoding="utf-8")
    print(f"wrote {out}")


def do_check(args):
    rpath = Path(args.report)
    data = json.loads(rpath.read_text(encoding="utf-8"))
    base = rpath.parent
    errors, warns, used = [], [], set()

    def need(path, label):
        if not path:
            return None
        used.add(Path(path).name)
        p = base / path
        if not p.exists():
            errors.append(f"MISSING image {path} ({label})")
            return None
        return p

    for s in data.get("states", []):
        t = s.get("title", "?")
        pb, pa = need(s.get("before"), t), need(s.get("after"), t)
        for k in ("before", "after"):
            need((s.get("motion") or {}).get(k), t + " motion")
        if not s.get("changes"):
            errors.append(f"state '{t}' lists no changes")
        ib = ia = None
        try:
            ib = open_img(pb) if pb else None
            ia = open_img(pa) if pa else None
        except ImportError:
            warns.append("Pillow not installed: pixel checks skipped")
        if ib and ia and ib.size != ia.size:
            errors.append(f"state '{t}': before is {ib.size} but after is {ia.size}; crop them the same way")
        ref = ia or ib
        if ref and s.get("size") and list(ref.size) != list(s["size"]):
            errors.append(f"state '{t}': size {s['size']} does not match the image {list(ref.size)}")
        for c in s.get("changes", []):
            ct = f"'{t}' / '{c.get('title', '?')}'"
            box = c.get("box")
            if not box:
                if not c.get("note"):
                    errors.append(f"{ct}: no box and no note saying why it is not in the picture")
                continue
            if ref:
                x, y, w, h = box
                if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > ref.width or y + h > ref.height:
                    errors.append(f"{ct}: box {box} is outside the {ref.width}x{ref.height} image")
                elif ib and ia:
                    from PIL import ImageChops
                    if ImageChops.difference(ib.crop((x, y, x + w, y + h)), ia.crop((x, y, x + w, y + h))).getbbox() is None:
                        warns.append(f"{ct}: before and after are identical inside the box; the picture does not show this change")
    for s in data.get("new_states", []):
        need(s.get("image"), s.get("title", "?"))
    img = base / "img"
    if img.exists():
        for p in img.glob("*"):
            if p.name not in used:
                warns.append(f"img/{p.name} is not referenced by the report")
    print(f"{len(data.get('states', []))} state(s), {len(data.get('bugs', []))} bug fix(es), {len(errors)} error(s), {len(warns)} warning(s)")
    for e in errors:
        print("  ERROR:", e)
    for w in warns:
        print("  warn:", w)
    sys.exit(1 if errors else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("copy")
    c.add_argument("--local", required=True)
    c.add_argument("--docs", required=True)
    c.add_argument("--round", type=int, required=True)
    for k in ("top", "height", "left", "width"):
        c.add_argument(f"--{k}", type=int)
    c.add_argument("shots", nargs="+")
    for name in ("build", "check"):
        sub.add_parser(name).add_argument("report")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    {"copy": do_copy, "build": do_build, "check": do_check}[args.cmd](args)


if __name__ == "__main__":
    main()
