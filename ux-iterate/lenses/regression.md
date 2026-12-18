# Lens: Regression (round 2 and later only)

Your only job is to find what got worse. Do not propose new improvements and do not re-review the
page from scratch; the other lenses do that.

## Inputs you should have been given
- The previous round's `report.json` (its `states`/`bugs` = what changed, `working`, `not_acted`) and its
  `notes.md` (the user's notes).
- The findings ledger (`ux_review/FINDINGS.md`): items marked `fixed` are what you verify still
  hold, and items marked `applied` (changed but not fully proven) are what you try to prove or disprove; `declined`/`deferred` items only matter if they've visibly worsened.
- The previous round's **after** screenshots and this round's **before** screenshots of the same
  states. If this round's before shots equal the previous after shots, differences mean something
  changed outside the iteration loop (e.g. other work on the app).

## Two modes
- **Next-round regression check** (default, below): compare the previous round's state with the
  current one.
- **Fallout pass** (run by the main agent at the end of a round, before the report): you are given
  this round's fresh *after* screenshots (and data) and a short list of what was changed. Judge only
  what those *changes* broke or made worse: truncated or clipped text (placeholders, labels), faint
  or tiny new controls, discoverability lost when something was removed or hidden, layout that now
  shifts, new contrast/name problems on changed elements, behavior that no longer works. Use the same
  three-list format. This is the place to catch a fix's own side effects in the round that made them.

## What to do
1. For each item in the previous "What changed": find its screenshot pair and confirm the fix is
   still present in the current shots. Report each as holding, partially holding, or undone.
2. For each item in "What's working": confirm it still holds. Report any that no longer do.
3. Compare previous-after and current-before shot by shot for **unintended differences**: shifted
   layout, changed spacing or sizes, new truncation or wrapping, color or font changes, missing or
   duplicated elements, new visual noise.
4. Check "Your notes": did the user's comments get addressed or silently dropped?
5. Check "Findings not acted on" for anything that has since become worse (e.g. grown with data).

## Report format
Three short lists, nothing else:
- **Regressions** (most severe first): what it was, what it is now, which screenshots.
- **Partially holding / drifting**: things heading the wrong way.
- **Confirmed holding**: one line per previous change or "what's working" item that you verified.

If you find no regressions, say so plainly and list what you verified. Do not invent issues to
fill the list.

## Skip
- New improvement ideas. If one is unavoidable to mention, put it in one line at the end,
  clearly labeled "out of scope for this lens".
- Differences that are the intended effect of a change in the previous report.

## References (read what your finding needs, at `$HOME/.claude/skills/ux-iterate/`)
- `references/heuristics.md`: the severity scale, when judging how bad a regression is.
Cite a source in the finding only when it sharpens the point. Fetch the live page when the exact wording matters; never put project or user details into a search or URL.

## Lessons from past rounds
<!-- Append short, project-agnostic lessons here. -->
