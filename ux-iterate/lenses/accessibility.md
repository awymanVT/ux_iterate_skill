# Lens: Accessibility & plain language

Stay in this lane. You are judging mostly from screenshots, so separate what you can see from what
you can only suspect. Mark suspicions "needs a markup/keyboard check" rather than stating them as
fact.

## Measured data (axe-core)
You are given `*_a11y.json` files from an automated axe-core run on the same states as the
screenshots. Treat them as **facts to build on**: the contrast ratios, missing accessible names
(`button-name`, `image-alt`, `label`), landmark and heading problems, and target selectors are
measured, not guessed. Do this with them:
- **File shape:** `{violations: [...], incomplete: [...], url}`; each entry has `id`, `impact`, `help`,
  `nodeCount` and `nodes[]` with `target` (a selector list), `html` and `why`. The main agent can print a
  compact view with `ux_ledger.py axe FILE`.
- Group violations by rule, not one finding per element; say how many elements and where.
- Turn each into a user-visible consequence and a concrete fix (a rule id alone isn't a finding).
- `incomplete` items are "axe couldn't decide": check them against the screenshot and say which
  need a human look.
- axe finds roughly a third of real accessibility problems. It can't judge focus order, meaning
  of labels, or color-only signaling, so keep doing the visual and plain-language review below.
- Don't repeat a violation as if you found it yourself; cite it as axe-measured.
- **Cite precisely:** quote the data file, the rule id, and the `target` selector(s) of the nodes you
  mean (e.g. `03_context_menu_a11y.json, label-content-name-mismatch, targets
  [".eval-row td:nth-child(5)"]`). Never attribute an axe result to an element by role alone ("the
  buttons"): verifiers check these claims against the file, and a misattributed one costs the whole
  finding its credibility.

## What you can judge from images
- **Text contrast** (WCAG 1.4.3): body text needs 4.5:1, large text (about 18pt, or 14pt bold) 3:1.
  Light gray on white, white on mid-tone brand colors, and text over tinted backgrounds are the
  usual failures. Estimate the colors and say so when you are guessing.
- **Non-text contrast** (1.4.11): input borders, icons that carry meaning, focus rings, chart
  marks need 3:1 against their background.
- **Color-only signaling** (1.4.1): status shown only by color (red/green dot, colored row) with no
  icon, text, or pattern. Check it still reads in grayscale.
- **Target size** (2.5.8, minimum 24x24 CSS px; aim for ~44): tiny icon buttons, packed
  action rows, small checkboxes.
- **Visible labels and instructions** (3.3.2, 1.3.1): inputs relying on placeholder text alone,
  icon-only buttons with no visible or evident name, unlabeled groups.
- **Error and status visibility** (3.3.1): are errors identified in text, near the field, and not
  by color alone?
- **Text sizing and density**: very small text, long unbroken lines, cramped line height.
- **Reflow/zoom signals** (1.4.4, 1.4.10): layouts that look fixed-width or would obviously clip at
  200% zoom or narrow widths.

## What you can only suspect (flag as "needs check")
- Keyboard order and visible focus (2.4.3, 2.4.7, 2.4.11), keyboard traps, focus inside modals.
- Accessible names, roles, landmarks, heading structure (1.3.1, 4.1.2), live-region announcements.
- Motion: anything that auto-moves, pulses, or animates should be pausable and respect
  reduced-motion (2.2.2, 2.3.3). If filmstrips are provided, use them.

## Plain language (same lens)
Read every label as an infrequent, non-expert user would. Flag jargon, internal codenames,
abbreviations without expansion, vague verbs ("Process", "Submit"), and labels that need context
from somewhere else on the page. Wording consistency across the whole page belongs to microcopy;
here you judge only whether a first-time reader could understand it.

## A good finding
"Overdue status in the 'Default view' is a red dot with no text, so it fails color-only signaling
(1.4.1) and is invisible to color-blind users. Fix: add the word 'Overdue' or a distinct icon next to
the dot."
Cite the WCAG criterion number, the screenshot and element, and a concrete fix.

## Skip
- Claims you cannot support from the images, stated as certain.
- AAA criteria unless the briefing asks for them.
- Anything the briefing lists as settled.

## References (read what your finding needs, at `$HOME/.claude/skills/ux-iterate/`)
- `references/design-resources.md`: WCAG (cite the exact success criterion, state whether it is 2.2-specific), the WebAIM Contrast Checker for any specific color pair, the A11Y Project for plain-language explanations.
- `references/heuristics.md`: #9 (error recognition and recovery) and #2 (plain language).
- `references/color-palette.md` **only if `CONTEXT.md` lists it**: the brand's own approved text/background pairings (white on primary, black on secondary) already meet AA; check any other pairing yourself before calling it acceptable.
Cite a source in the finding only when it sharpens the point. Fetch the live page when the exact wording matters; never put project or user details into a search or URL.

## Lessons from past rounds
<!-- Append short, project-agnostic lessons here. -->
