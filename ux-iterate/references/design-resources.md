# Supplemental Design Resources

Nielsen's 10 heuristics (`references/heuristics.md`) are the backbone, but
some findings need a more specific, citable standard behind them than a
heuristic name alone. Pull from these when that's the case. Fetch the live
page rather than trusting memorized specifics — these sources are revised
independently of this skill, and a stale remembered detail (an old WCAG
success criterion number, a superseded pattern recommendation) is worse than
no citation.

## Nielsen Norman Group (NN/g) — nngroup.com

The primary source for this skill. Beyond the 10 heuristics, NN/g publishes
topic-specific articles worth pulling in when a finding is more specific
than a heuristic covers:
- Forms and data entry patterns
- Navigation and information architecture (nav menus, mega-menus, facets)
- F-shaped/Z-shaped reading patterns and visual hierarchy
- Mobile usability
- Government/civic and complex-form usability specifically

Search nngroup.com for the specific pattern in question rather than
generalizing from the 10 heuristics alone when a finding is about, say,
mega-menu design or form-field grouping — NN/g has dedicated research on
most common UI patterns.

## WCAG — w3.org/WAI/WCAG22 (or current version)

The accessibility standard. Use when a finding is specifically about
contrast, keyboard access, screen reader compatibility, target size, motion,
or any other WCAG success criterion — cite the specific success criterion
(e.g. "WCAG 2.2 SC 1.4.3 Contrast (Minimum)") rather than a vague
"accessibility issue." Some organizations (many government bodies, for example) still target
WCAG 2.1 AA at minimum; note if a finding is 2.2-specific in case the audience is still
targeting 2.1.

**WebAIM Contrast Checker** (webaim.org/resources/contrastchecker) — use to
verify any specific color-pair contrast claim rather than eyeballing it.

**The A11Y Project** (a11yproject.com) — plainer-language companion to WCAG,
useful for explaining *why* an accessibility finding matters to a developer
without an accessibility background, and for checklists.

## Baymard Institute — baymard.com

Large-sample UX research benchmarks, particularly strong for:
- Form design and checkout/application flows
- Search and filtering
- E-commerce patterns (less relevant to most state sites, but their form and
  search research generalizes well to any complex multi-field form)

Useful when a finding is about a specific form-UX pattern (e.g. inline
validation timing, address-field structure, error message placement) and a
citable, research-backed best practice strengthens the recommendation.

## Laws of UX — lawsofux.com

A reference for the cognitive/perceptual principles behind a finding, when
"this violates heuristic X" would benefit from naming the underlying
mechanism:
- **Fitts's Law** — target size and distance (small/distant tap targets)
- **Hick's Law** — more choices, slower decisions (overloaded menus/forms)
- **Jakob's Law** — users expect your site to work like other sites they
  already know (ties directly to heuristic 4, consistency and standards)
- **Miller's Law** — working memory limits (~7 items), relevant to
  recognition-vs-recall findings and long unsegmented lists/menus
- **Aesthetic-Usability Effect** — users perceive more aesthetic designs as
  more usable, which cuts both ways: it can mask real usability problems in
  a review, so don't let polish substitute for checking the heuristics

Use these to explain *why* a finding is a problem in terms a developer can
reason about for future decisions, not just to cite as jargon.

## USWDS — designsystem.digital.gov

A reference for *implementation* patterns on a government site — if a recommendation is
"use a combobox instead of this custom dropdown," USWDS's current component
catalog is a reasonable concrete pointer for how to build the fix. Fetch
live; don't assume a remembered component name/class still matches the
current version.

## Material Design — m3.material.io

Useful as a cross-check for common component behavior conventions
(navigation patterns, form field states, elevation/layering for modals and
overlays) when NN/g doesn't have a specific article on the pattern in
question. Treat as a secondary reference, not the primary standard, for a
government site.
