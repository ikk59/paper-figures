---
name: figure-compose
description: Template-transfer figures for papers, reports and PPT — extract style tokens from reference A, layout skeleton from reference B, symbol grammar from reference C, and render the user's own confirmed content through three JSON contracts (style_tokens.json, layout_skeleton.json, content.json), confirmation gates (brief → style board → graybox wireframe → 2–3 variants → select/refine), preserve/revision lists and bbox defect evidence. Do NOT use for data charts, pure data-chart style transfer, or 1:1 faithful redraws/micro-edits; standard flowcharts belong to general draw.io workflows.
---

# figure-compose

Template transfer = **borrow abstract conventions** (A palette/style tokens + B layout skeleton + C symbol grammar) and render **the user's own content**. Never copy reference pixels, unique artwork, or third-party text. All output goes through the bundled `figure_kit` (vendored under `scripts/figure_kit`; authoritative source in this repository is `figure-kit/figure_kit/`).

## Route first (one owner per task)

| Request | Owner |
|---|---|
| Data chart or chart style transfer | a dedicated data-chart workflow; pure data-figure style transfer is out of scope |
| 1:1 faithful redraw of a reference figure, paper-grade redraw, drawio micro-edit | `figure-redraw` |
| Standard flowchart/sequence/ER/class/ordinary block diagram | a general draw.io workflow |
| Structure/schematic template transfer: A colors + B layout + C symbols + my content | **figure-compose (this skill)** |
| Full slide deck / poster, generative illustration, TikZ | out of scope |

Do not start rendering if the task is actually one of the rows above.

## Three contracts (always three files, schema-validated)

1. **`style_tokens.json`** — style layer from reference A: `color_roles` (background, primary_accent, secondary_accent, neutral, warning + optional semantic roles), `palette`, `fonts` (family, sizes, weights), `lines`, `shapes`, `arrows`, `spacing`, `texture`, `accessibility`, `source_refs` (borrow / do-not-borrow / use), `do_not_borrow`.
2. **`layout_skeleton.json`** — skeleton layer from reference B: `canvas`, `panels` (id/bbox/role/reading_order/capacity), `slots` (id/panel/type/bbox/max_items/max_chars/aspect), `flow`, `constraints`, `source_refs`.
3. **`content.json`** — content layer from the user: `story`, `modules` (exact labels, details, slot_id, badge/semantic_role), `edges`, `labels_exact` (verbatim manifest), `annotations`, `data_slots`, `claims` (claim → source), `confirmed_by_user`. **No invented modules, edges, data or claims.**

Schemas live in `scripts/figure_kit/schemas/`. Validate early and after every edit:

```powershell
python scripts/compose_tools.py validate --style contracts/style_tokens.json --layout contracts/layout_skeleton.json --content contracts/content.json --report review/contracts_report.json --write-accessibility
```

`ok: false` (schema/reference/label/contrast errors) stops the pipeline. Capacity overflow is a **warning**: adjust slot sizes/content, don't force-fit. `confirmed_by_user: false` warns — get explicit confirmation before rendering/finalizing.

## Confirmation gates (do not skip unless user explicitly says "直接出")

1. **Brief** — complete `references/brief-template.md`: story/claim, venue/scene (paper/report/PPT), must-have content + sources, reference table per reference image (**borrow / do-not-borrow / use**), hard constraints (language, size, B/W print, accessibility). **Missing fields → ask; do not start.** Save as `reference/brief.md` and check the deterministic gate:
   ```powershell
   python scripts/compose_tools.py check-brief --brief reference/brief.md
   ```
   Exit 1 lists missing sections — stop and ask the user; do not render.
2. **Style board** — from A: fill `style_tokens.json`, run:
   ```powershell
   python scripts/compose_tools.py styleboard --style contracts/style_tokens.json --out out
   ```
   Shows color roles, palette + grayscale simulation, typography, lines/shapes/arrows, spacing, computed contrast/grayscale checks. Show board + summary; get confirmation.
3. **Wireframe** — from B: fill `layout_skeleton.json` (and draft `content.json` labels/slots), run:
   ```powershell
   python scripts/compose_tools.py wireframe --layout contracts/layout_skeleton.json --content contracts/content.json --out out
   ```
   Graybox panels/slots/flow/capacity. Show it; get confirmation. If content does not fit, adjust slot geometry/capacity or ask to cut content — never silently shrink below readable sizes or overflow.
4. **Variants** — render 2–3 variants from the confirmed contracts (C symbol grammar + tokens):
   ```powershell
   python scripts/compose_tools.py variants --style contracts/style_tokens.json --layout contracts/layout_skeleton.json --content contracts/content.json --out out
   ```
   Produces `v1..v3.drawio/png/svg` + `out/variants.json`. Review full exports/crops, write defect evidence with **bbox** + severity (`critical`/`major`/`minor`) and **preserve/revision** lists (`review/defects.json`, `review/preserve_revision.json`).
5. **Select & refine** — user chooses a variant; record selection and revisions. Each layer can be rolled back and redone independently (re-open that gate).
6. **Finalize** — after selection:
   ```powershell
   python scripts/compose_tools.py finalize --project . --variant v1
   python scripts/fig_cli.py check . --reexport --json-out review/final_check.json
   python scripts/compose_tools.py report --project . --variant v1 --visual-reviewed "<what you actually inspected>"
   ```
   Writes `figure.drawio`, `exports/figure.png|svg|pdf`, `figure_manifest.json`, `README.md` through `figure-kit`, runs hard checks, updates checks; `--force` only if `.drawio` was manually edited (backup kept). `report` writes `review/transfer_quality_report.json` with token exact hits, slot/reading-order alignment, exact-label check and soft visual-review note; it exits non-zero if token/layout/content checks fail.

## Conflict rules & preservation

- **Readability wins; style yields.** Contrast (text ≥ 4.5:1, large ≥ 3:1, key graphics ≥ 3:1), minimum font sizes, and exact labels are non-negotiable.
- **Semantic colors by role, not position**: map warning/primary/secondary according to meaning; don't mechanically swap fills across references. Record `do_not_borrow` items to prevent averaging/style drift.
- Preserve tokens/geometry/labels listed in `preserve`; list every change in `revision` with evidence. Bbox coordinates are in page px.
- VLM/visual review is **soft** evidence only; hard checks (`check --reexport`) gate delivery. Automatic fix loops ≤ 3 rounds; keep previous versions via `.figure_kit/history/`; roll back on hard regression.
- Paper vs PPT: separate files/templates (PPT 16:9 separate layout/dimensions), never scale one drawing to fake the other.
- Copyright: borrow palette/layout conventions/symbol grammar only; no pixel/vector extraction, no copied text or marks, no tracing. README records reference sources and citation hints (`Style inspired by ...` / `Redrawn/adapted from ...` when applicable). Synthetic/illustrative anchors must be declared as such.

## Delivery package & report

Project package: `reference/` (brief, anchors/source notes), `contracts/` (3 JSON), `review/` (contracts report, defects, preserve/revision, final checks), `out/` (style board, wireframe, variants), root final `figure.drawio`, `exports/` (PNG 2×, SVG, PDF), `figure_manifest.json`, `README.md`. Clean `.venv`/caches/temp crops from deliverables.

Quality report must contain: token exact-hit check (roles/values from style tokens used), layout slot/order/alignment check against skeleton, content text/type check against `content.json`/`labels_exact`, visual inspection conclusion (with crop paths), hard-check summary, unresolved/illustrative/needs_review items, and the selected variant + preserve/revision lists.

## References

- `references/brief-template.md` — required brief fields + ready-to-copy template.
- `references/style-taxonomy.md` — style dimensions and adjective→token translation.
- `references/layout-capacity.md` — canvas/panels/slots/capacity/wireframe rules.
- `references/pitfalls.md` — failure modes & checks.
