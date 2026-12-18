# ux_iterate_skill

A [Claude Code](https://claude.com/claude-code) skill that runs feedback-iteration rounds on a web UI:
it captures the running app (screenshots, motion filmstrips, axe-core results, computed styles), gets
independent reviewer-agent critiques, has verifier agents try to disprove each finding, applies fixes,
proves them on the exact element, and writes an interactive before/after report.

## Install

This repo contains two skills. `ux-iterate-loop` is built on `ux-iterate` (it uses its capture scripts,
ledger, lenses and references), so install both:

```bash
cp -r ux-iterate ux-iterate-loop ~/.claude/skills/
```

- `/ux-iterate`: a fixed number of review rounds (default 2) with a before/after report.
- `/ux-iterate-loop`: an autonomous loop on one page or component that repeats observe, critique,
  verify, fix and prove until it converges, stalls, regresses or hits a budget.

Requirements: Python 3 and [Playwright for Python](https://playwright.dev/python/) (with a browser
installed) for `scripts/ux_capture.py`.

## Optional: brand palette checking

Copy `ux-iterate/references/color-palette.example.md` to `color-palette.md`, replace the placeholder
colors with your brand's, and list it under `## Standards` in your project's `CONTEXT.md`.

## Third-party code

`ux-iterate/scripts/vendor/axe.min.js` is [axe-core](https://github.com/dequelabs/axe-core) by Deque
Systems, used under the Mozilla Public License 2.0 (see `axe.LICENSE`). The files in
`ux-iterate/references/` summarize publicly available guidance (Nielsen Norman Group, WCAG, and others)
and link to the sources.

## License

MIT for the original code in this repo (see `LICENSE`). The vendored axe-core file keeps its own MPL 2.0 license.
