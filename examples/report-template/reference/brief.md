# Compose brief — report-template (synthetic example)

## 1. Story / claim
Rain-garden issue reports move through a two-stage service flow: intake on the left, then triage and close-out on the right.

## 2. Output scene
- Primary: report figure on a 960 x 540 px canvas (16:9), exported as PNG 2x, SVG and single-page PDF.
- Venue: pending_venue; this is a synthetic illustrative example for the paper-figures repository.
- Language: English labels.

## 3. Must-have content + sources
- All labels come from `contracts/content.json` (12 exact labels: title, title detail, and five step labels with details).
- Relationships: report -> inbox, inbox -> field check, field check -> maintenance task, maintenance task -> close-out summary.
- Claims: none about the real world; the figure is a synthetic process illustration.
- Data: none (no data charts, no datasets).
- Content owner/confirmation: synthetic fixture authored for the paper-figures example; `confirmed_by_user` and confirmation gates are simulated by the example author.

## 4. Reference roles
| Ref | Anchor (path + status) | Borrow | Do NOT borrow | Use |
|---|---|---|---|---|
| A | `reference/A_palette.svg` (synthetic illustrative) | palette and semantic color roles | layout, typography, text, marks | `contracts/style_tokens.json` |
| B | `reference/B_layout.svg` (synthetic illustrative) | two-stage left-to-right flow, reading order, proportions | colors, typography, text | `contracts/layout_skeleton.json` |
| C | `reference/C_symbols.svg` (synthetic illustrative) | numbered badges, rounded step cards, block arrows | brand marks, icon art, text | `variants` |

All three anchors are original vector specimens authored for this repository; no third-party figure was used.

## 5. Hard constraints
- Canvas 960 x 540 px, 16:9, safe margin 24 px.
- Font: Arial (the build script substitutes another installed sans-serif family in a scratch copy when Arial is unavailable).
- Body/label sizes at least 10 px; text contrast >= 4.5:1; graphical contrast >= 3:1; grayscale-distinct accents.
- Every exact label in `contracts/content.json` must appear verbatim.
- Deliverables: editable `.drawio`, PNG 2x, SVG, single-page PDF, manifest and quality report.

## 6. Out of scope / non-goals
- No data charts, photographs, external icons or generated imagery.
- Not a real municipal service report; illustrative labels only.
- No pixel or vector extraction from any published figure.

## 7. Gate log
- [x] Brief confirmed — simulated by the example author for this synthetic fixture
- [x] Style board inspected — generated in the scratch build output (`out/`)
- [x] Wireframe inspected — generated in the scratch build output (`out/`)
- [x] Variants reviewed, chosen: `v1` — selected for semantic borders and numbered badges
- [x] Final package checked (`check --reexport`) — run by the example build script
