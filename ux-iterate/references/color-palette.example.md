# Brand Color Palette (EXAMPLE TEMPLATE)

This is a placeholder. To use brand-palette checking on your project:

1. Copy this file to `color-palette.md` (same folder) and replace the colors below with your
   brand's real palette. Keep each color on a markdown table row with a `#rrggbb` code in
   backticks; `scripts/ux_palette.py` reads every such row.
2. List `references/color-palette.md` in the `## Standards` section of your project's
   `CONTEXT.md`, otherwise reviewers ignore it.
3. Note the source and fetch date of your palette so a stale snapshot is easy to spot.

The colors below are made up for illustration; they are not a real brand.

Source: <link to your brand guidelines>, fetched <YYYY-MM-DD>.

## Core brand color

| | |
|---|---|
| HEX | `#0b6e4f` |
| RGB | 11, 110, 79 |
| Overlay text | White |

Default for primary actions and brand identity moments.

## Primary palette — overlay text is white

| Name | HEX | RGB |
|---|---|---|
| Deep green | `#0a3d2e` | 10, 61, 46 |
| Navy | `#1d3557` | 29, 53, 87 |
| Brick | `#8b2f2f` | 139, 47, 47 |
| Charcoal | `#303030` | 48, 48, 48 |

## Secondary / accent palette — overlay text is black

| Name | HEX | RGB |
|---|---|---|
| Sky | `#5bb8d4` | 91, 184, 212 |
| Amber | `#f2b134` | 242, 177, 52 |
| Sand | `#d9d2c5` | 217, 210, 197 |

## Accessibility note

Record your brand's approved text/background pairings here if it publishes any. For any pairing
not listed, check contrast yourself (for example with the WebAIM Contrast Checker) and confirm
WCAG AA before calling it acceptable or unacceptable in a finding.
