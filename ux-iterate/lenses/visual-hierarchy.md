# Lens: Visual hierarchy & information density

Stay in this lane. Wording belongs to the microcopy lens, contrast/focus to accessibility, click
paths to interaction, style consistency to design-consistency. Mention them only if they directly
change what the eye does.

## What to look for
- **First-glance read**: squint at the screenshot. What does the eye land on first, second, third?
  Does that order match what the user most needs (status, the thing to act on, the number that
  matters)?
- **Scannability**: can someone find one item among many in under ~3 seconds? Look at alignment
  edges, row rhythm, group separation, and whether labels and values are visually distinct.
- **Grouping** (Gestalt proximity/similarity/common region): related things close together and
  unrelated things separated by more space than the gaps within a group. Borders and backgrounds
  used only where they add grouping information.
- **Emphasis budget**: too many bold/colored/boxed elements means none stand out. Count the loudest
  things on the screen; there should be few.
- **Color used meaningfully vs. decoratively**: does each accent color map to one meaning? Is a
  saturated color spent on something that isn't important?
- **Density under real data**: judge from the fullest screenshot, not the emptiest. Long names,
  big counts, many rows: does it truncate, wrap badly, overflow, or push key actions off screen?
- **Whitespace**: enough to separate groups, not so much that related data needs scrolling to
  compare.
- **Chart or number display**, if present: is the key comparison the easiest one to make? Are units
  and scales obvious?

## Reference points
- Nielsen "aesthetic and minimalist design": every extra unit of information competes with the
  relevant units.
- Gestalt principles; F/Z-pattern scanning as a sanity check, not a rule.
- Laws of UX: Hick's law (too many choices at once), Miller's law (chunking), Fitts's law (size and
  distance of primary targets).

## A good finding
"In the 'Default view' shot, the six status chips and the three action buttons are all the same
visual weight, so the eye has no entry point. Fix: make the primary action filled and the rest
outlined; mute the chips to a single neutral tone except for the overdue one."
Name the screenshot, the element, why it hurts scanning, and a concrete change that fits the
creative-freedom level.

## Skip
- Personal taste in palette or font with no clarity impact.
- Anything the briefing lists as settled.
- Problems visible only with data you can't see in the screenshots. Say what extra state you'd
  need instead of guessing.

## References (read what your finding needs, at `$HOME/.claude/skills/ux-iterate/`)
- `references/heuristics.md`: #8 Aesthetic and minimalist design (does anything steal attention from the task), #1 Visibility of system status.
- `references/design-resources.md`: Laws of UX (Hick's, Miller's, Aesthetic-Usability Effect) to explain *why* a layout overloads; NN/g on reading patterns and visual hierarchy.
Cite a source in the finding only when it sharpens the point. Fetch the live page when the exact wording matters; never put project or user details into a search or URL.

## Lessons from past rounds
<!-- Append short, project-agnostic lessons here as rounds show which findings were useful or noisy. -->
