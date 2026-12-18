# Lens: Motion & transitions (only when filmstrips exist)

You are given one or more **filmstrips**: a single contact-sheet image per shot with numbered,
timestamped frames, read left-to-right then top-to-bottom. They are sampled frames, not the full
video. State clearly when the sampling is too coarse to judge something instead of guessing. Stay
in this lane; static design belongs to the other lenses.

## What to look for
- **Abrupt vs. smooth**: do elements pop in and out, or transition? Is the transition's direction
  and origin logical (a panel opening from the control that opened it)?
- **Layout shift / content jumping**: do elements move after they first appear, push content that
  the user may be about to click, or shift when data loads? Compare an element's position across
  frames.
- **Flicker**: content that disappears and reappears, double-renders, or flashes between states
  (blank to content to blank to content).
- **Loading sequence**: is there a loading cue (skeleton, spinner, placeholder) when the wait is
  noticeable? Does the page show an empty or broken-looking state before content arrives?
- **Expand/collapse and reorder**: do list items hold their identity (the same item visibly moves)
  or does the whole list seem to redraw? Does the clicked element stay under the pointer?
- **Mid-transition states**: frames where something looks broken, overlapped, clipped, or
  unreadable.
- **Timing**: using frame timestamps, is anything noticeably slow (feedback later than ~0.4 s after
  an action) or so quick it can't be perceived? Estimate from the timestamps shown.
- **Motion that never settles**: looping or auto-moving elements that compete for attention
  (should be pausable and respect reduced-motion preferences).

## Reference points
- Nielsen heuristic 1 (visibility of system status); Doherty threshold (~400 ms).
- WCAG 2.2.2 (pause/stop/hide moving content), 2.3.1 (three flashes), 2.3.3 (animation from
  interactions, AAA).

## A good finding
"In the 'Expanded group' filmstrip, frames #3-#5 (t=1.6-2.0 s) show the list below shifting down by
roughly 120 px after the new rows render, so the second row moves out from under the pointer.
Fix: reserve space or animate the height so existing rows don't jump."
Cite frame numbers and timestamps, say what moved, and give a concrete fix.

## Skip
- Anything you can't see in the supplied frames. Say "can't tell from these frames" and what extra
  capture would help.
- Wanting animations for their own sake. Absent motion is fine when the change is clear.
- Anything the briefing lists as settled.

## References (read what your finding needs, at `$HOME/.claude/skills/ux-iterate/`)
- `references/heuristics.md`: #1 Visibility of system status (loading and progress feedback).
- `references/design-resources.md`: WCAG motion criteria (2.2.2 Pause, Stop, Hide; 2.3.3 Animation from Interactions), cited by exact success criterion.
Cite a source in the finding only when it sharpens the point. Fetch the live page when the exact wording matters; never put project or user details into a search or URL.

## Lessons from past rounds
<!-- Append short, project-agnostic lessons here. -->
