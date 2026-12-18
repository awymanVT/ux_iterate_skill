# Lens: Visual design consistency & clarity

Stay in this lane: is the visual language coherent, and does every visual cue say something clear?
Page-level emphasis and scan order belong to the hierarchy lens, contrast ratios to accessibility.
You compare like with like.

## Measured data (computed-style inventory)
You are given `*_styles.json` files: counts of every distinct text color, background, border
color, font size/weight/family, line height, border radius, shadow and padding/gap value actually
used in the rendered page, with a `summary` of how many distinct values each category has
(including `distinct_neutrals`: how many are near-gray). Use the numbers instead of eyeballing:
- Many distinct values in a category that should come from a small scale (sizes, radii, grays,
  spacing) is a finding; the long tail of count-1 or count-2 values is where one-offs hide.
- Cite the numbers and the specific values ("11 distinct grays; `#999` and `#9a9a9a` are both used")
  and propose which to standardize on, preferring the most-used value.
- A count only shows how many values exist, not where. Use the screenshots to say where the
  inconsistency is visible, and say so when you can't tell.
- **Cite precisely:** quote the file and the exact values and counts you rely on (`01_default_styles.json:
  borderRadius distinct=6, values 3px/4px/6px/8px/10px/12px`), not a paraphrase.
- Browser defaults and third-party widgets add legitimate noise; don't flag values that clearly
  belong to a component library unless they visibly clash.

## What to look for
- **Same thing, same look**: all buttons of one rank, all inputs, badges, cards, table rows, links,
  and icons should look identical wherever they appear. List each deviation with where it is.
- **Color** (palette discipline, meaning): few distinct hues; each accent has one job; the same
  status has the same color everywhere; tints and shades come from one family rather than
  one-off hex values. Gray text and borders: how many different grays are in play?
- **Shapes**: corner radii (should come from a small set), border weight and color, shadow/elevation
  levels, divider styles. Mixed sharp and rounded corners within one component family is a smell.
- **Typography**: size scale (few distinct sizes with clear roles), weights (few), line height,
  line length, alignment (left-aligned text and numbers right-aligned in columns), font family
  count. Heading levels should look different from each other and the same wherever they recur.
- **Spacing rhythm**: padding and gaps on a consistent scale (4/8-based or similar); equal things
  spaced equally; alignment edges shared across sections.
- **Icons**: one style (outline vs. filled, stroke weight, size), meaning obvious or paired with a
  label, same icon for the same concept.
- **State styling**: hover/active/selected/disabled/focused treatments that follow one convention
  and are distinguishable from each other.
- **Cue clarity**: does a visual cue (badge, color, icon, border) say what it means without a
  legend? Can two different meanings be confused because they look alike?
- **Alignment and polish**: pixel-level misalignment, orphaned elements, inconsistent edge
  padding, clipped or overlapping elements.

## Reference points
- Design-system thinking: tokens for color, type, radius, spacing, elevation.
- Gestalt similarity: things that look alike are read as the same kind of thing.
- Nielsen heuristic 4 (consistency and standards), internal and external.

## A good finding
"Primary buttons use three different blues and two corner radii (6px on the toolbar, 3px in the
popup). Fix: define one primary-button style and apply it to both; use the toolbar's 6px radius."
Name the instances, what differs, and which one to standardize on.

## Skip
- Differences that are deliberate and meaningful (a destructive button is meant to look different).
- Replacing the project's existing visual language with your own taste; judge consistency within
  it, unless the creative-freedom level is `reimagine`.
- Anything the briefing lists as settled.

## References (read what your finding needs, at `$HOME/.claude/skills/ux-iterate/`)
- `references/heuristics.md`: #4 Consistency and standards.
- `references/color-palette.md` and `scripts/ux_palette.py` **only if `CONTEXT.md` lists the brand palette**: you are given the palette-check output (each color on-palette, near, off-palette or neutral, with use counts). Use it for brand findings: name the high-count drifted colors and the brand color to standardize on. Browser and third-party-widget colors are legitimate noise.
- `references/design-resources.md`: USWDS and Material Design as cross-checks for component conventions; design-token thinking.
Cite a source in the finding only when it sharpens the point. Fetch the live page when the exact wording matters; never put project or user details into a search or URL.

## Lessons from past rounds
<!-- Append short, project-agnostic lessons here. -->
