# Lens: Interaction & workflow efficiency

Stay in this lane: can the user finish real tasks quickly and safely? Visual weight belongs to
hierarchy, wording to microcopy. You judge mostly from screenshots of states reached by clicking,
so reason from what the controls and states imply.

## What to look for
- **Task walk-through**: pick the 3-5 most likely user tasks for this page (from the briefing) and
  count the clicks, scrolls, and decisions each takes. Name the task and the count. Which steps are
  redundant or hidden?
- **Primary vs. secondary actions**: is the most common action the easiest to find and hit? Are
  rare or risky actions further away?
- **Ambiguous scope** (the highest-value catch): two similar-looking controls with different blast
  radii ("Reassign" one item vs. "Reassign All"), bulk actions next to single actions, buttons whose
  target (this row? this group? everything?) isn't clear before clicking.
- **Error prevention and recovery** (Nielsen 5 and 9): confirmation for destructive or hard-to-undo
  actions, undo where possible, defaults that prevent mistakes, clear way out of every popup.
- **Defaults**: sort order, expanded/collapsed state, selected tab, filters. Do they serve the common
  workflow, or does every visit begin with the same clicks to undo the defaults?
- **Status and feedback** (Nielsen 1): after an action, does the user know it worked, what changed,
  and where to look?
- **Control fit**: right widget for the job (toggle vs. checkbox, select vs. radio, date picker vs.
  text), appropriate for the data volume.
- **State persistence**: does filtering, expansion, or scroll position survive an action or
  refresh, where users would expect it to?
- **Flexibility** (Nielsen 7): shortcuts or bulk paths for frequent users that don't clutter the
  path for new ones.

## Reference points
- Nielsen heuristics 1 (visibility of status), 3 (user control and freedom), 5 (error prevention),
  6 (recognition over recall), 7 (flexibility and efficiency).
- Fitts's law (size and distance of targets), Hick's law (number of choices), Doherty threshold
  (feedback within ~400 ms feels instant).

## A good finding
"Task: reassign one overdue item. In 'Reassign popup' the 'Reassign All' button sits directly beside
'Reassign' with identical styling; a mis-click changes the whole group. Fix: separate them, show the
count in the label ('Reassign all 14'), and style the bulk action as secondary."
State the task, the steps or hazard, and a concrete fix.

## Skip
- Redesigns outside the creative-freedom level in the briefing.
- Anything the briefing lists as settled.
- Hypothetical workflows unrelated to the page's actual users.

## References (read what your finding needs, at `$HOME/.claude/skills/ux-iterate/`)
- `references/heuristics.md`: #1 status, #3 control and freedom, #5 error prevention, #6 recognition over recall, #7 flexibility and efficiency (weighs heavily for repeat-use staff tools), #9 error recovery, #10 help.
- `references/design-resources.md`: Fitts's and Hick's Laws, Jakob's Law, Baymard on forms, search and filtering, NN/g on navigation and complex forms.
Cite a source in the finding only when it sharpens the point. Fetch the live page when the exact wording matters; never put project or user details into a search or URL.

## Lessons from past rounds
<!-- Append short, project-agnostic lessons here. -->
