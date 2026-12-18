# Lens: Content & microcopy

Stay in this lane: the words. Whether a label is comprehensible to a newcomer is shared with the
accessibility lens; you own consistency, tone, and economy across the whole target.

## What to look for
- **Terminology consistency**: one concept, one name, everywhere. List any concept that appears
  under two or more names (e.g. "Assignee" / "Owner" / "Assigned to"; "Delete" / "Remove").
- **Label clarity**: verbs that say what will happen ("Reassign 14 items" over "Submit" or "OK");
  nouns that match the user's vocabulary, not the database's.
- **Button text**: specific, parallel in structure across the page, with Cancel and confirm clearly
  distinguished.
- **Headings and section titles**: do they describe contents, or restate the obvious?
- **Numbers and dates**: consistent formats, units, pluralization ("1 items"), and abbreviations.
- **Empty, error, and confirmation messages**: say what happened, why if useful, and what to do
  next, without blame or jargon. An empty state should explain itself.
- **Length and economy**: delete words that add nothing; check truncation and wrapping of real
  strings.
- **Tone**: consistent voice and level of formality across the page.
- **Skim test**: read only headings, buttons, and labels top to bottom. Does the page still tell a
  coherent story?
- **Case and punctuation**: sentence vs. title case used consistently; trailing periods and
  ellipses applied consistently.

## Reference points
- Nielsen heuristic 2 (match between system and real world) and 4 (consistency and standards).
- Plain-language guidance: short words and sentences, active voice, front-load the key word.

## A good finding
"The same action is 'Reassign' in the group header, 'Change owner' in the row menu, and 'Assign to'
in the popup title. Fix: use 'Reassign' everywhere, and make the popup title 'Reassign 3 items'."
Quote the exact current text, give the exact replacement, and name where it appears.

## Skip
- Pure style preference when both versions are equally clear and consistent.
- Rewording text that is legal, regulatory, or listed as settled in the briefing.
- Text you cannot read in the screenshots. Ask for a closer capture instead of guessing.

## References (read what your finding needs, at `$HOME/.claude/skills/ux-iterate/`)
- `references/heuristics.md`: #2 Match with the real world (plain language, no internal jargon), #4 Consistency and standards (same word, same meaning), #9 Error messages, #10 Help and documentation.
- `references/design-resources.md`: NN/g, and the A11Y Project for plain-language guidance.
Cite a source in the finding only when it sharpens the point. Fetch the live page when the exact wording matters; never put project or user details into a search or URL.

## Lessons from past rounds
<!-- Append short, project-agnostic lessons here. -->
