"""
Reusable Playwright capture tool for UI/UX review cycles.

Drives a running web app and captures, per named "shot" in a JSON config: a full-page screenshot,
optional mid-shot screenshots, a motion filmstrip, axe-core accessibility data, a computed-style
inventory, and element probes. Each shot gets its own fresh browser context, so one shot's clicks can
never leak state into another's, and a shot that fails never stops the others.

Usage:
    python scripts/ux_capture.py <config.json> [--out-dir DIR] [--only NAME[,NAME...]]
                                 [--no-record | --record-shots NAME[,NAME...]] [--no-data]
                                 [--fps N] [--max-frames N] [--keep-frames] [--no-clean]
    python scripts/ux_capture.py --version

Exit code is 1 if any shot failed (a "<shot>__FAILED.png" diagnostic screenshot is saved for each).

Config schema (see ux_capture.example.json for a worked example):
{
  "base_url": "http://localhost:5000/",
  "viewport": {"width": 1500, "height": 1000},
  "out_dir": "<local root>/round_1/before",   # per-machine capture folder; --out-dir overrides
  "ready_selector": "table tbody tr",     # wait until this is visible after load (recommended)
  "ready_js": "<js expression>",           # optional: also wait until this is truthy (e.g. no "Loading" text left)
  "settle_ms": 400,                        # then wait until the DOM is quiet for this long
  "wait_until": "load",                    # goto wait: load | domcontentloaded | networkidle
  "default_wait_ms": 1500,                 # fixed wait ONLY if no ready_selector / settle_ms is set
  "action_wait_ms": 800,                   # pause after each action (override per action: "wait_ms")
  "action_timeout_ms": 10000,              # any single action/wait fails after this
  "nav_timeout_ms": 60000,
  "record": {"fps": 5, "max_frames": 9, "columns": 3, "thumb_width": 640, "diff_threshold": 0.25},
  "shots": [ ... ]
}

Per-shot keys:
  "name"                       required; used for every output file
  "url"                        navigate here instead of base_url (cover several routes in one run)
  "actions"                    list of actions (below)
  "ready_selector", "settle_ms", "wait_until"   override the config-level readiness settings
  "record": false              opt this shot out of video recording (on by default)
  "expand_scroll_containers": true   before the final screenshot, grow inner scroll areas to their full
                               height so rows below the fold appear (virtualized grids still only
                               render what is in view)

Actions - each has exactly ONE verb key; optional "wait_ms" and "nth" (0-based) apply where sensible:
  {"click": css}                        {"click_text": "Review", "selector": "button"}
  {"right_click": css}                  (legacy form {"click": css, "right_click": true} also works)
  {"hover": css}
  {"fill": css, "value": "text"}        {"select": css, "value": "option label"}
  {"press": "Escape", "on": css?}       key name per Playwright; "on" focuses an element first
  {"scroll_to": css}                    scroll the element into view
  {"scroll_by": 600, "within": css?}    scroll the page, or an inner container, down by N px. FAILS the shot
                                        if nothing moved (add "allow_noop": true to accept that); if the
                                        named container does not scroll but a descendant does, it scrolls
                                        that one and prints a WARNING naming it. Hover warns if the target
                                        is outside the viewport.
  {"wait_for": css}                     {"wait_for_text": "Loaded"}      {"wait_ms": 1000}
  {"screenshot": "label", "full_page": true, "expand": false}
                                        writes <shot>__<label>.png NOW (e.g. with a popup open)
  {"collect": "label", "screenshot": false}
                                        writes <shot>__<label>_a11y.json and _styles.json NOW
  {"probe": "label", "selector": css, "props": ["backgroundColor","color"]}
                                        writes <shot>__<label>_probe.json: for the first matches,
                                        computed styles, visibility and size. Use it to PROVE a fix
                                        took effect on the exact element, not just on an aggregate.
  {"dismiss": true}                     close the open popup safely: Escape, then a Close/Cancel
                                        control. Never clicks Save/Submit/OK/Approve/Confirm/Send/Yes.

Shots end in whatever state the actions leave them, and the browser context is discarded afterward,
so leaving a popup open is safe and is usually what a reviewer needs to see. The real safety rule is:
NEVER add an action that clicks Save, Submit, Approve, Confirm, Send, Delete, or Yes without the user's
explicit go-ahead for that exact click. Capture must never be what writes to a database.

Readiness: with "ready_selector" the script waits for it to be visible (up to nav_timeout_ms), then
for "settle_ms" of DOM quiet (default 400). Without it, it waits "settle_ms" if given, else the fixed
"default_wait_ms". After each screenshot it warns if the image looks blank (page probably not ready).

Outputs per shot (in the out dir; previous outputs for the shot are cleared first unless --no-clean):
  <shot>.png                      final full-page screenshot
  <shot>__<label>.png/.json       mid-shot screenshots, data snapshots, probes
  <shot>_a11y.json                axe-core violations + "incomplete" items (end state)
  <shot>_styles.json              computed-style inventory (end state)
  <shot>.webm + _filmstrip.png    only if something moved after load (see below)
  <shot>__FAILED.png + .txt       only if the shot failed (the picture and the full error)
  capture_meta.json               per-shot capture times; with --src (or "source_dir" in the plan) the newest
                                  source file's time, whether source changed during the run, and groups of
                                  byte-identical screenshots (printed as WARNINGs too)

Motion recording (on by default): near-duplicate frames are dropped and the rest thinned to
max_frames, so a shot yields at most ONE filmstrip image. If nothing moves after the page loads
(2 or fewer distinct frames) the recording and filmstrip are dropped. Frames are decoded into a temp
directory with ffmpeg ($UX_FFMPEG, then PATH, then the ffmpeg Playwright installs) using the cheap
"-r N" output rate; --keep-frames copies the chosen frames to <shot>_frames/. Needs Pillow + numpy.

Hard data (on by default; --no-data skips): axe-core is vendored in scripts/vendor/axe.min.js (or set
$UX_AXE_JS). Everything here is a read-only inspection.
"""

import argparse
import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

VERSION = "2.2"

RECORD_DEFAULTS = {
    "fps": 5,               # frames extracted per second of video before dedupe
    "max_frames": 9,        # hard cap on frames in the filmstrip (one image regardless)
    "columns": 3,           # filmstrip grid columns
    "thumb_width": 640,     # px width of each frame in the filmstrip
    "diff_threshold": 0.25, # mean gray-level difference (0-255) vs last kept frame to count as "changed"
}

VERBS = ("click", "click_text", "right_click", "hover", "fill", "select", "press", "scroll_to",
         "scroll_by", "wait_for", "wait_for_text", "wait_ms", "screenshot", "collect", "probe", "dismiss")

DEFAULT_PROBE_PROPS = ["color", "backgroundColor", "fontSize", "fontWeight", "borderRadius",
                       "borderTopColor", "borderTopWidth", "opacity", "display", "visibility"]

FORBIDDEN_CLICK = re.compile(r"\b(save|submit|ok|approve|confirm|send|delete|remove|yes|apply|finali[sz]e)\b", re.I)


# --------------------------------------------------------------------------- filesystem helpers


def rm_tree(path, retries=4):
    """Remove a directory tree, retrying briefly (Windows file locks), and warn if it survives."""
    path = Path(path)
    for i in range(retries):
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            return True
        time.sleep(0.3 * (i + 1))
    print(f"  warning: could not remove {path} (file lock?) - delete it manually")
    return False


def clean_shot_outputs(out_dir, name):
    """Delete a previous run's files for this shot only, so re-runs never mix old and new output."""
    exact = {f"{name}.png", f"{name}.webm", f"{name}_filmstrip.png", f"{name}_a11y.json",
             f"{name}_styles.json", f"{name}_frames", f"{name}_rawvideo"}
    for p in Path(out_dir).iterdir():
        if p.name in exact or p.name.startswith(f"{name}__"):
            rm_tree(p) if p.is_dir() else p.unlink(missing_ok=True)


# --------------------------------------------------------------------------- video helpers


def find_ffmpeg():
    env = os.environ.get("UX_FFMPEG")
    if env and Path(env).is_file():
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    roots = []
    if os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        roots.append(Path(os.environ["PLAYWRIGHT_BROWSERS_PATH"]))
    if os.environ.get("LOCALAPPDATA"):
        roots.append(Path(os.environ["LOCALAPPDATA"]) / "ms-playwright")
    roots += [Path.home() / ".cache" / "ms-playwright", Path.home() / "Library" / "Caches" / "ms-playwright"]
    for root in roots:
        for cand in sorted(root.glob("ffmpeg-*/ffmpeg*"), reverse=True):
            if cand.is_file() and cand.suffix.lower() in ("", ".exe"):
                return str(cand)
    return None


def extract_frames(ffmpeg, video_path, frames_dir, fps):
    """Decode the video to PNGs in frames_dir. Returns (paths, effective_fps); raises RuntimeError.
    Tries the cheap '-r N' output rate first (works with Playwright's stripped ffmpeg, which has no
    fps filter), then a full decode at Playwright's native 25 fps."""
    pattern = str(frames_dir / "f_%04d.png")
    base = [ffmpeg, "-y", "-loglevel", "error", "-i", str(video_path)]
    attempts = [(base + ["-r", str(fps), pattern], fps), (base + [pattern], 25)]
    last_err = "no frames produced"
    for cmd, eff_fps in attempts:
        for old in frames_dir.glob("f_*.png"):
            old.unlink()
        proc = subprocess.run(cmd, capture_output=True, text=True)
        paths = sorted(frames_dir.glob("f_*.png"))
        if proc.returncode == 0 and paths:
            return paths, eff_fps
        lines = (proc.stderr or "").strip().splitlines()
        last_err = lines[-1] if lines else last_err
    raise RuntimeError(last_err)


def select_frames(paths, max_frames, diff_threshold):
    """Drop near-duplicate frames (vs. the last kept one, so slow fades still accumulate), always keep
    first and last, then evenly thin to max_frames. Returns (indices into paths, distinct count)."""
    import numpy as np
    from PIL import Image

    kept, prev = [], None
    for i, p in enumerate(paths):
        with Image.open(p) as im:
            arr = np.asarray(im.convert("L").resize((160, 100)), dtype=np.int16)
        if prev is None or np.abs(arr - prev).mean() > diff_threshold:
            kept.append(i)
            prev = arr
    if kept[-1] != len(paths) - 1:
        kept.append(len(paths) - 1)  # end state is always worth seeing
    distinct = len(kept)
    if len(kept) > max_frames:
        picks = sorted({round(k * (len(kept) - 1) / (max_frames - 1)) for k in range(max_frames)})
        kept = [kept[k] for k in picks]
    return kept, distinct


def build_filmstrip(paths, indices, fps, out_path, columns, thumb_width):
    from PIL import Image, ImageDraw

    thumbs = []
    for n, idx in enumerate(indices, start=1):
        with Image.open(paths[idx]) as im:
            im = im.convert("RGB")
            h = round(im.height * thumb_width / im.width)
            im = im.resize((thumb_width, h), Image.LANCZOS)
        draw = ImageDraw.Draw(im)
        label = f"#{n}  t={idx / fps:.2f}s"
        draw.rectangle([0, 0, 8 * len(label) + 12, 22], fill=(0, 0, 0))
        draw.text((6, 5), label, fill=(255, 255, 0))
        thumbs.append(im)

    pad = 8
    cell_h = thumbs[0].height
    cols = min(columns, len(thumbs))
    rows = math.ceil(len(thumbs) / cols)
    sheet = Image.new("RGB", (cols * thumb_width + (cols + 1) * pad, rows * cell_h + (rows + 1) * pad), (40, 40, 40))
    for k, im in enumerate(thumbs):
        r, c = divmod(k, cols)
        sheet.paste(im, (pad + c * (thumb_width + pad), pad + r * (cell_h + pad)))
    sheet.save(out_path)


def make_filmstrip(video_path, shot_name, out_dir, rec, keep_frames):
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        print(f"  no ffmpeg found - kept {video_path}, no filmstrip (set UX_FFMPEG or install ffmpeg)")
        return
    tmp = Path(tempfile.mkdtemp(prefix="ux_frames_"))  # outside the output folder: locks can't pollute it
    try:
        paths, eff_fps = extract_frames(ffmpeg, video_path, tmp, rec["fps"])
        indices, distinct = select_frames(paths, rec["max_frames"], rec["diff_threshold"])
        if distinct <= 2:  # blank-load -> loaded page is all that happened; nothing moved
            Path(video_path).unlink(missing_ok=True)
            print("  no motion detected - dropped the recording (the screenshot covers this shot)")
            return
        out_path = Path(out_dir) / f"{shot_name}_filmstrip.png"
        build_filmstrip(paths, indices, eff_fps, out_path, rec["columns"], rec["thumb_width"])
        if keep_frames:
            keep_dir = Path(out_dir) / f"{shot_name}_frames"
            keep_dir.mkdir(exist_ok=True)
            for i in indices:
                shutil.copy2(paths[i], keep_dir / paths[i].name)
        print(f"  filmstrip {out_path} ({len(indices)} frames shown; {len(paths)} extracted, {distinct} distinct)")
    except RuntimeError as e:
        print(f"  could not decode {video_path} with {ffmpeg}: {e} - kept the .webm, no filmstrip")
    except ImportError as e:
        print(f"  filmstrip needs Pillow and numpy ({e}) - kept {video_path}")
    finally:
        rm_tree(tmp)


# --------------------------------------------------------------------------- data collection

STYLES_JS = """
() => {
  const counts = {};
  const bump = (k, v) => { if (v === undefined || v === null || v === '') return;
    (counts[k] = counts[k] || {})[v] = ((counts[k] || {})[v] || 0) + 1; };
  const clear = (c) => !c || c === 'rgba(0, 0, 0, 0)' || c === 'transparent';
  for (const el of document.body.querySelectorAll('*')) {
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    if (r.width === 0 || r.height === 0 || cs.visibility === 'hidden' || cs.display === 'none') continue;
    if (['SCRIPT','STYLE','NOSCRIPT','LINK','META'].includes(el.tagName)) continue;
    const hasText = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    if (hasText) {
      bump('textColor', cs.color); bump('fontSize', cs.fontSize); bump('fontWeight', cs.fontWeight);
      bump('fontFamily', cs.fontFamily.split(',')[0].trim().replace(/["']/g, ''));
      bump('lineHeight', cs.lineHeight);
    }
    if (!clear(cs.backgroundColor)) bump('background', cs.backgroundColor);
    if (parseFloat(cs.borderTopWidth) > 0 && !clear(cs.borderTopColor)) bump('borderColor', cs.borderTopColor);
    if (cs.borderTopWidth !== '0px') bump('borderWidth', cs.borderTopWidth);
    if (cs.borderTopLeftRadius !== '0px') bump('borderRadius', cs.borderTopLeftRadius);
    if (cs.boxShadow && cs.boxShadow !== 'none') bump('boxShadow', cs.boxShadow);
    for (const prop of ['paddingTop','paddingRight','paddingBottom','paddingLeft','rowGap','columnGap']) {
      const v = cs[prop]; if (v && v !== '0px' && v !== 'normal') bump('spacing', v);
    }
  }
  return counts;
}
"""

AXE_JS = """
async () => {
  const slim = (list) => list.map(v => ({
    id: v.id, impact: v.impact, help: v.help, helpUrl: v.helpUrl,
    wcag: (v.tags || []).filter(t => /^wcag[0-9]/.test(t)),
    nodeCount: v.nodes.length,
    nodes: v.nodes.slice(0, 8).map(n => ({
      target: n.target, html: (n.html || '').slice(0, 160),
      why: (n.failureSummary || '').replace(/\\s+/g, ' ').slice(0, 320)
    }))
  }));
  const r = await axe.run(document, {resultTypes: ['violations', 'incomplete']});
  return {violations: slim(r.violations), incomplete: slim(r.incomplete), url: location.href};
}
"""

PROBE_JS = """
([selector, props, limit]) => {
  const els = [...document.querySelectorAll(selector)];
  return {selector, count: els.length, matches: els.slice(0, limit).map((el, i) => {
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    const style = {}; for (const p of props) style[p] = cs[p];
    return {index: i, tag: el.tagName.toLowerCase(), classes: el.className && el.className.toString().slice(0, 120),
      text: (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 60),
      visible: r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none',
      rect: {x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height)}, style};
  })};
}
"""

SETTLE_JS = """
([quietMs, maxMs]) => new Promise(resolve => {
  const start = Date.now();
  let t = setTimeout(done, quietMs);
  const mo = new MutationObserver(() => { clearTimeout(t); if (Date.now() - start > maxMs) return done(); t = setTimeout(done, quietMs); });
  mo.observe(document, {subtree: true, childList: true, attributes: true, characterData: true});
  function done() { mo.disconnect(); resolve(); }
})
"""

EXPAND_JS = """
() => { let n = 0;
  for (const el of document.querySelectorAll('*')) {
    const cs = getComputedStyle(el);
    if (/(auto|scroll)/.test(cs.overflowY) && el.scrollHeight > el.clientHeight + 4) {
      el.style.height = el.scrollHeight + 'px'; el.style.maxHeight = 'none'; el.style.overflowY = 'visible'; n++;
    }
  }
  return n; }
"""


def find_axe():
    env = os.environ.get("UX_AXE_JS")
    if env and Path(env).is_file():
        return Path(env)
    bundled = Path(__file__).resolve().parent / "vendor" / "axe.min.js"
    return bundled if bundled.is_file() else None


def _rgb(value):
    m = re.match(r"rgba?\((\d+),\s*(\d+),\s*(\d+)", value)
    return tuple(int(x) for x in m.groups()) if m else None


def summarize_styles(counts):
    out = {"summary": {}, "values": {}}
    for key, table in counts.items():
        ordered = sorted(table.items(), key=lambda kv: -kv[1])
        out["summary"][key] = {"distinct": len(ordered), "total_uses": sum(table.values())}
        out["values"][key] = [{"value": v, "count": c} for v, c in ordered[:25]]
        if key in ("textColor", "background", "borderColor"):
            neutrals = [v for v, _ in ordered if (rgb := _rgb(v)) and max(rgb) - min(rgb) <= 8]
            out["summary"][key]["distinct_neutrals"] = len(neutrals)
    return out


async def collect_data(page, out_dir, stem, axe_path):
    """Write <stem>_a11y.json and <stem>_styles.json for the page's current state."""
    parts = []
    try:
        styles = summarize_styles(await page.evaluate(STYLES_JS))
        (Path(out_dir) / f"{stem}_styles.json").write_text(json.dumps(styles, indent=1), encoding="utf-8")
        sm = styles["summary"]
        parts.append("styles: " + ", ".join(f"{k}={sm[k]['distinct']}" for k in
                     ("textColor", "background", "fontSize", "borderRadius") if k in sm))
    except Exception as e:  # never let inspection break the screenshot run
        parts.append(f"styles failed ({str(e).splitlines()[0]})")
    if axe_path:
        try:
            try:
                await page.add_script_tag(path=str(axe_path))
            except Exception:  # page CSP can block injected tags; evaluate() is not subject to it
                await page.evaluate(axe_path.read_text(encoding="utf-8"))
            axe = await page.evaluate(AXE_JS)
            (Path(out_dir) / f"{stem}_a11y.json").write_text(json.dumps(axe, indent=1), encoding="utf-8")
            parts.append(f"axe: {len(axe['violations'])} violations, {len(axe['incomplete'])} need review")
        except Exception as e:
            parts.append(f"axe failed ({str(e).splitlines()[0]})")
    else:
        parts.append("axe skipped (no scripts/vendor/axe.min.js)")
    print(f"  data {stem}: " + "; ".join(parts))


def looks_blank(path):
    """True if the screenshot is (near-)uniform, i.e. the page probably hadn't rendered yet."""
    try:
        import numpy as np
        from PIL import Image
        with Image.open(path) as im:
            arr = np.asarray(im.convert("L").resize((200, 200)), dtype=np.float32)
        return float(arr.std()) < 2.0
    except Exception:
        return False


# --------------------------------------------------------------------------- actions


def locator_for(page, action):
    nth = action.get("nth", 0)
    if "click_text" in action:
        return page.locator(action.get("selector", "button"), has_text=action["click_text"]).nth(nth)
    for verb in ("click", "right_click", "hover", "fill", "select", "scroll_to"):
        if isinstance(action.get(verb), str):
            return page.locator(action[verb]).nth(nth)
    raise ValueError(f"action needs a selector string: {action}")


def verb_of(action):
    # "collect" and "probe" take priority: "screenshot" is a modifier of collect, a verb elsewhere.
    for first in ("collect", "probe"):
        if first in action:
            return first
    present = [v for v in VERBS if v in action and not (v == "right_click" and action[v] is True)]
    if not present:
        raise ValueError(f"unrecognized action (valid verbs: {', '.join(VERBS)}): {action}")
    return present[0]


async def dismiss_popup(page):
    """Close the open popup without ever choosing a committing control."""
    await page.keyboard.press("Escape")
    await page.wait_for_timeout(400)
    candidates = page.locator('[role="dialog"] button, dialog button, [aria-modal="true"] button, .modal button')
    for i in range(await candidates.count()):
        el = candidates.nth(i)
        if not await el.is_visible():
            continue
        label = ((await el.inner_text()) or "").strip() + " " + (await el.get_attribute("aria-label") or "")
        if FORBIDDEN_CLICK.search(label):
            continue
        if re.search(r"\b(cancel|close|dismiss|back)\b|^[x×✕\s]+$", label.strip(), re.I):
            await el.click()
            return


SCROLL_PAGE_JS = """(px) => { const e = document.scrollingElement || document.documentElement;
  const before = e.scrollTop; window.scrollBy(0, px);
  return {moved: e.scrollTop !== before, top: e.scrollTop, range: e.scrollHeight - e.clientHeight}; }"""

# Scroll the element; if it did not move, try its first scrollable descendant (overflow auto/scroll with
# more content than room) and say which one worked.
SCROLL_WITHIN_JS = """(el, px) => {
  const tryScroll = (n) => { const b = n.scrollTop; n.scrollBy(0, px); return n.scrollTop !== b; };
  if (tryScroll(el)) return {moved: true, top: el.scrollTop, range: el.scrollHeight - el.clientHeight};
  for (const n of el.querySelectorAll('*')) {
    const o = getComputedStyle(n).overflowY;
    if ((o === 'auto' || o === 'scroll') && n.scrollHeight > n.clientHeight + 1 && tryScroll(n)) {
      const cls = (n.className && n.className.toString().trim().split(/\\s+/)[0]) || '';
      return {moved: true, top: n.scrollTop, range: n.scrollHeight - n.clientHeight,
              via: n.tagName.toLowerCase() + (n.id ? '#' + n.id : cls ? '.' + cls : '')};
    }
  }
  return {moved: false, top: el.scrollTop, range: el.scrollHeight - el.clientHeight};
}"""


def verb_target(action):
    for k in ("hover", "click", "scroll_to", "fill", "select"):
        if k in action:
            return action[k]
    return action.get("selector", "?")


async def run_action(page, shot_name, action, out_dir, axe_path, collect, cfg):
    """Run one action. Returns a list of warning strings (empty if none); raises if the action failed."""
    warnings = []
    verb = verb_of(action)
    wait_ms = action.get("wait_ms", cfg["action_wait_ms"])

    if verb == "wait_ms":
        await page.wait_for_timeout(action["wait_ms"])
        return warnings
    if verb == "collect":
        if collect:
            await collect_data(page, out_dir, f"{shot_name}__{action['collect']}", axe_path)
        if action.get("screenshot"):
            await page.screenshot(path=str(Path(out_dir) / f"{shot_name}__{action['collect']}.png"), full_page=True)
        return warnings
    if verb == "screenshot":
        if action.get("expand"):
            await page.evaluate(EXPAND_JS)
        path = Path(out_dir) / f"{shot_name}__{action['screenshot']}.png"
        await page.screenshot(path=str(path), full_page=action.get("full_page", True))
        print(f"  screenshot {path}")
        return warnings
    if verb == "probe":
        props = action.get("props", DEFAULT_PROBE_PROPS)
        result = await page.evaluate(PROBE_JS, [action["selector"], props, action.get("limit", 5)])
        path = Path(out_dir) / f"{shot_name}__{action['probe']}_probe.json"
        path.write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(f"  probe {path.name}: {result['count']} match(es) for {action['selector']}")
        return warnings

    if verb == "dismiss":
        await dismiss_popup(page)
    elif verb == "press":
        if action.get("on"):
            await page.locator(action["on"]).nth(action.get("nth", 0)).focus()
        await page.keyboard.press(action["press"])
    elif verb == "scroll_by":
        # A scroll that moves nothing used to pass silently and produced identical screenshots for two
        # rounds (the named container was not the element that scrolls). Measure scrollTop, fall back to
        # the first scrollable descendant, and fail the shot if nothing moved (unless "allow_noop": true).
        if action.get("within"):
            moved = await page.locator(action["within"]).first.evaluate(SCROLL_WITHIN_JS, action["scroll_by"])
        else:
            moved = await page.evaluate(SCROLL_PAGE_JS, action["scroll_by"])
        if moved.get("via"):
            warnings.append(f"scroll_by within {action['within']!r} moved nothing; scrolled {moved['via']} instead "
                            f"(use that selector in the plan)")
        if not moved["moved"] and not action.get("allow_noop"):
            raise RuntimeError(f"scroll_by {action['scroll_by']} moved nothing"
                               + (f" within {action['within']!r}" if action.get("within") else "")
                               + f" (scrollTop stayed {moved['top']}, scrollable range {moved['range']}px): "
                               "name the element that actually scrolls, or add \"allow_noop\": true")
    elif verb == "wait_for":
        await page.wait_for_selector(action["wait_for"], state="visible")
    elif verb == "wait_for_text":
        await page.get_by_text(action["wait_for_text"]).first.wait_for(state="visible")
    elif verb == "scroll_to":
        await locator_for(page, action).scroll_into_view_if_needed()
    elif verb == "hover":
        loc = locator_for(page, action)
        await loc.hover()
        box = await loc.bounding_box()
        vp = cfg["viewport"]
        if not box or box["y"] + box["height"] <= 0 or box["y"] >= vp["height"] \
                or box["x"] + box["width"] <= 0 or box["x"] >= vp["width"]:
            warnings.append(f"hover target {verb_target(action)!r} is outside the viewport after hovering "
                            "(a full-page screenshot will not show the hover state clearly; scroll it into view first)")
    elif verb == "fill":
        await locator_for(page, action).fill(action["value"])
    elif verb == "select":
        await locator_for(page, action).select_option(label=action["value"])
    elif verb == "right_click":
        await locator_for(page, action).click(button="right")
    elif verb in ("click", "click_text"):
        loc = locator_for(page, action)
        await loc.click(button="right" if action.get("right_click") is True else "left")
    await page.wait_for_timeout(wait_ms)
    return warnings


# --------------------------------------------------------------------------- capture


async def wait_ready(page, shot, cfg):
    url = shot.get("url", cfg["base_url"])
    until = shot.get("wait_until", cfg["wait_until"])
    await page.goto(url, wait_until=until, timeout=cfg["nav_timeout_ms"])
    ready = shot.get("ready_selector", cfg.get("ready_selector"))
    settle = shot.get("settle_ms", cfg.get("settle_ms"))
    if ready:
        await page.wait_for_selector(ready, state="visible", timeout=cfg["nav_timeout_ms"])
        settle = 400 if settle is None else settle
    ready_js = shot.get("ready_js", cfg.get("ready_js"))
    if ready_js:
        # A JS expression that must become truthy. Use it when a selector isn't enough, e.g. Blazor Server
        # prerenders the page, then resets it to "Loading..." when the circuit connects:
        #   "document.querySelectorAll('tr.eval-row').length > 0 && !document.body.innerText.includes('Loading')"
        settle = 400 if settle is None else settle
        # The condition can pass on a prerendered page that then resets, so after the page settles
        # re-check it, and wait again if it no longer holds (up to 4 attempts).
        for _ in range(4):
            await page.wait_for_function(ready_js, timeout=cfg["nav_timeout_ms"])
            await page.evaluate(SETTLE_JS, [settle, 10000])
            if await page.evaluate(f"Boolean({ready_js})"):
                settle = 0
                break
    if settle:
        await page.evaluate(SETTLE_JS, [settle, 10000])
    elif not ready:
        await page.wait_for_timeout(cfg["default_wait_ms"])


async def run_shot(browser, shot, cfg, out_dir, record, rec_cfg, keep_frames, collect, axe_path):
    name = shot["name"]
    result = {"name": name, "ok": True, "error": None, "warnings": []}
    ctx_args = {"ignore_https_errors": True, "viewport": cfg["viewport"]}
    raw_dir = Path(out_dir) / f"{name}_rawvideo"
    if record:
        ctx_args["record_video_dir"] = str(raw_dir)
        ctx_args["record_video_size"] = cfg["viewport"]
    context = await browser.new_context(**ctx_args)
    context.set_default_timeout(cfg["action_timeout_ms"])
    page = await context.new_page()
    video = page.video if record else None
    try:
        await wait_ready(page, shot, cfg)
        for action in shot.get("actions", []):
            for w in await run_action(page, name, action, out_dir, axe_path, collect, cfg) or []:
                result["warnings"].append(w)
                print(f"  WARNING {name}: {w}")
        if shot.get("expand_scroll_containers"):
            n = await page.evaluate(EXPAND_JS)
            print(f"  expanded {n} scroll container(s)")
        if collect:
            await collect_data(page, out_dir, name, axe_path)
        out_path = Path(out_dir) / f"{name}.png"
        await page.screenshot(path=str(out_path), full_page=True)
        print(f"captured {out_path}")
        if looks_blank(out_path):
            msg = "screenshot looks blank - set ready_selector (or a longer settle_ms) so the page is ready"
            result["warnings"].append(msg)
            print(f"  WARNING {name}: {msg}")
    except Exception as e:
        result["ok"] = False
        result["error"] = str(e).strip().splitlines()[0] if str(e).strip() else type(e).__name__
        print(f"FAILED {name}: {result['error']}")
        try:
            # The full error next to the picture, so nobody has to guess why the shot failed.
            (Path(out_dir) / f"{name}__FAILED.txt").write_text(str(e), encoding="utf-8")
            await page.screenshot(path=str(Path(out_dir) / f"{name}__FAILED.png"), full_page=False)
        except Exception:
            pass
    finally:
        try:
            await context.close()  # finalizes the video file
        except Exception:
            pass

    if video:
        try:
            raw = Path(await video.path())
            if result["ok"]:
                final = Path(out_dir) / f"{name}.webm"
                shutil.move(str(raw), str(final))
                make_filmstrip(final, name, out_dir, rec_cfg, keep_frames)
        except Exception as e:
            print(f"  video handling failed for {name}: {str(e).splitlines()[0]}")
        finally:
            rm_tree(raw_dir)
    return result


SOURCE_EXTS = (".razor", ".cs", ".cshtml", ".css", ".scss", ".js", ".ts", ".tsx", ".jsx", ".vue", ".html", ".svelte")
SOURCE_SKIP = {"bin", "obj", "node_modules", ".git", "wwwroot", "packages", "TestResults"}


def newest_source(src):
    """(mtime, path) of the most recently modified source file under src, or None."""
    best = None
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in SOURCE_SKIP]
        for f in files:
            if f.lower().endswith(SOURCE_EXTS):
                p = os.path.join(root, f)
                try:
                    m = os.path.getmtime(p)
                except OSError:
                    continue
                if best is None or m > best[0]:
                    best = (m, p)
    return best


def file_md5(path):
    import hashlib
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


async def main(args):
    from playwright.async_api import async_playwright

    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    cfg = {
        "base_url": config["base_url"],
        "viewport": config.get("viewport", {"width": 1500, "height": 1000}),
        "default_wait_ms": config.get("default_wait_ms", 1500),
        "action_wait_ms": config.get("action_wait_ms", 800),
        "action_timeout_ms": config.get("action_timeout_ms", 10000),
        "nav_timeout_ms": config.get("nav_timeout_ms", 60000),
        "wait_until": config.get("wait_until", "load"),
        "ready_selector": config.get("ready_selector"),
        "settle_ms": config.get("settle_ms"),
    }
    out_dir = args.out_dir or config.get("out_dir", "ux_capture_out")

    rec_cfg = {**RECORD_DEFAULTS, **config.get("record", {})}
    if args.fps:
        rec_cfg["fps"] = args.fps
    if args.max_frames:
        rec_cfg["max_frames"] = max(2, args.max_frames)
    named = {n.strip() for n in args.record_shots.split(",")} if args.record_shots else set()
    only = {n.strip() for n in args.only.split(",")} if args.only else set()

    shots = [s for s in config["shots"] if not only or s["name"] in only]
    unknown = only - {s["name"] for s in config["shots"]}
    if unknown:
        raise SystemExit(f"--only names not in the plan: {', '.join(sorted(unknown))}")

    Path(out_dir).mkdir(parents=True, exist_ok=True)
    collect = not args.no_data
    axe_path = find_axe() if collect else None

    src = args.src or config.get("source_dir")
    src_before = newest_source(src) if src else None
    started = time.time()

    results = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        for shot in shots:
            if not args.no_clean:
                clean_shot_outputs(out_dir, shot["name"])
            record = (not args.no_record and shot.get("record", True)
                      and (not named or shot["name"] in named))
            res = await run_shot(browser, shot, cfg, out_dir, record, rec_cfg, args.keep_frames, collect, axe_path)
            res["captured_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            results.append(res)
        await browser.close()

    # Provenance: which source state these shots show, and whether the source changed while capturing.
    meta = {"version": VERSION, "started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(started)),
            "shots": {r["name"]: {"ok": r["ok"], "captured_at": r["captured_at"]} for r in results}}
    if src:
        src_after = newest_source(src)
        if src_after:
            meta["source_dir"] = str(src)
            meta["source_newest_file"] = src_after[1]
            meta["source_newest_mtime"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(src_after[0]))
            meta["source_changed_during_capture"] = bool(src_before and src_after[0] > started)
        if meta.get("source_changed_during_capture"):
            results[-1]["warnings"].append(
                f"source file {src_after[1]} was modified at {meta['source_newest_mtime']}, during this capture run: "
                "shots taken before that time may show a different build than later ones")
    # Identical screenshots under different names usually mean an interaction did nothing.
    seen = {}
    for r in results:
        for p in sorted(Path(out_dir).glob(f"{r['name']}*.png")):
            if p.name.endswith(("_filmstrip.png", "__FAILED.png")):
                continue
            seen.setdefault(file_md5(p), []).append(p.name)
    dup_groups = [g for g in seen.values() if len(g) > 1]
    for g in dup_groups:
        results[-1]["warnings"].append("identical screenshots: " + ", ".join(g)
                                       + " (an action between them probably did nothing)")
    meta["identical_screenshot_groups"] = dup_groups
    try:
        (Path(out_dir) / "capture_meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    except OSError:
        pass

    failed = [r for r in results if not r["ok"]]
    warned = [r for r in results if r["warnings"]]
    print(f"\nSummary: {len(results) - len(failed)}/{len(results)} shots captured"
          + (f", {len(failed)} FAILED" if failed else "") + (f", {len(warned)} with warnings" if warned else ""))
    for r in failed:
        print(f"  FAILED  {r['name']}: {r['error']}  (see {r['name']}__FAILED.png)")
    for r in warned:
        for w in r["warnings"]:
            print(f"  WARNING {r['name']}: {w}")
    return 1 if failed else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("config", nargs="?", help="Path to a shot-plan JSON config")
    parser.add_argument("--version", action="store_true", help="Print the script version and exit")
    parser.add_argument("--out-dir", help="Override the config's out_dir", default=None)
    parser.add_argument("--only", help="Only run these comma-separated shot names", default=None)
    parser.add_argument("--no-record", action="store_true", help="Disable video recording for this run (default: on)")
    parser.add_argument("--record-shots", help="Only record these comma-separated shot names", default=None)
    parser.add_argument("--fps", type=int, help="Frames extracted per second of video (default 5)", default=None)
    parser.add_argument("--max-frames", type=int, help="Max frames in a filmstrip (default 9)", default=None)
    parser.add_argument("--keep-frames", action="store_true", help="Keep the selected frames as individual PNGs")
    parser.add_argument("--no-data", action="store_true", help="Skip axe-core and computed-style data files")
    parser.add_argument("--no-clean", action="store_true", help="Don't clear a shot's previous outputs before capturing")
    parser.add_argument("--src", help="App source folder; its newest file's time is recorded in capture_meta.json "
                                      "and a warning is printed if source changed during the run", default=None)
    parsed = parser.parse_args()
    if parsed.version:
        print(VERSION)
        sys.exit(0)
    if not parsed.config:
        parser.error("config is required")
    sys.exit(asyncio.run(main(parsed)))
