---
name: figure-redraw
description: Paper/report/PPT-grade structural, framework, model-architecture and mixed figures, faithful 1:1 reference redraws, and micro-edits of existing editable draw.io figures. Uses the bundled figure-kit (native draw.io objects + embedded self-drawn SVG/PNG/JPG assets, manifest, hash source protection, hard QA, crops/compare). Do NOT use for data charts, standard flowcharts/sequence/ER/class diagrams, full slide decks, or manual pre-export polish.
---

# figure-redraw

Builds **paper-grade** diagrams that generic diagram tools cannot lay out faithfully: dense framework/model-architecture figures, mixed native + self-drawn asset figures, 1:1 reference redraws, and later micro-edits. Everything goes through the bundled `figure_kit` (vendored under `scripts/figure_kit`; authoritative source in this repository is `figure-kit/figure_kit/`).

## Route first (one owner per task)

| Request | Owner | Action |
|---|---|---|
| Data chart (bar/line/box/scatter/heatmap/confusion matrix as a chart/multi-panel statistical figure) | a dedicated data-chart workflow | Hand off; do not draw it here. |
| Standard flowchart, sequence, ER, class, mindmap, ordinary block diagram | a general draw.io workflow | Hand off; do not implement a generic layout engine here. |
| Paper/report/PPT-level framework, model architecture, mixed figure, 1:1 faithful reference redraw, micro-editing an existing `.drawio` figure | **figure-redraw (this skill)** | Use the pipeline below. |
| Full slide deck / poster, TikZ generation, pixel-level AI redraw, template transfer (A style + B layout + C symbols) | out of scope | Full deck → existing deck tools; template transfer → `figure-compose` if installed. |
| Manual object-level polish before export | a human using their editor | Never a script dependency. |

If the request is ambiguous, decide by **deliverable type**; if it is still unclear, ask one short question before building.

## Non-negotiables

- Source of truth is code/data/assets (`src/`, `data/`, `assets/`, `reference/`), not a hand-edited `.drawio`. Native text/shapes/edges must stay native; no full-figure raster/screenshot substitute.
- Every figure is one project directory with `figure_manifest.json`, `README.md`, editable source, and `exports/` (PNG 2×, SVG, PDF, optional compare/crops); see `references/edit-recipes.md`.
- Never invent data, formula symbols, or architecture details. Unclear items are flagged `needs_review` / `unverified` / `illustrative`; duplicate numbers only from supplied data files.
- `figure_manifest.json` is written by `figure-kit`. If the `.drawio` SHA-256 differs from the last generated hash, rebuild is **refused**; never bypass without explicit user approval (`--force` keeps a backup in `.figure_kit/history/`).
- Hard checks are gates; visual/VLM review is advisory evidence only. Automatic repair loops are capped at **3 rounds**; on a hard-check regression, roll back.
- No `.venv`, caches, or temporary crops inside the delivered project. Crops/compare go to `_qa/` or a temp directory.

## Environment check (once per session)

```powershell
python scripts/fig_cli.py doctor
```

`status: degraded` means draw.io Desktop CLI is missing: you may still generate `.drawio` and run structure checks, but must state **unrendered / visual verification unavailable** and not claim completion. Pillow is needed for crops/compare and raster `cover`; matplotlib is needed when formula assets are rendered with mathtext.

## Pipeline

### 1. Pick the mode and confirm before building

- **New figure** (`mode: new`): collect the content inventory, exact labels, relationships, venue/venue-pending, and constraints. If key content is missing, ask before drawing. For new diagrams one sketch/outline + bullet list is enough confirmation (no forced multi-variant). Save the confirmed outline in the project (brief/notes) before build.
- **Faithful redraw** (`mode: redraw`): reference image → write a structured analysis first: regions/reading order, exact label list, element and edge inventory, color roles, and what is unreadable/inferred. Then build at 1:1 canvas coordinates using native objects + self-drawn SVG/photo assets. Never embed original pixels; remove watermarks; keep caption; mark inferred text/formulas/values.
- **Micro-edit** (`mode: edit`): locate targets in `figure_manifest.json` → output a short **preserve / revision** plan → change source scripts/data/asset/formula files → rebuild → local crops + full-page QA → update manifest and README with a change summary.

### 2. Build through `figure-kit`

Use the builder API (see `references/edit-recipes.md` for a minimal build script):

- `DrawioBuilder(page_w, page_h, ...)` with readable IDs, native shapes/text/edges, `vtext(...)` for rotated labels, `image(..., fit="contain"|"cover")` for embedded SVG/PNG/JPG assets, and `group(...)` for groups.
- Write/build script uses `FigureProject.prepare_build(drawio_path, force=False)` → save builder → `commit_build(...)` with data/formulas/assets/template metadata → export → `record_exports` → `record_checks` → `write_readme(...)`.
- Data-driven mini charts/matrices read `data/*.json`; formulas come from `src/formulas.json` (or native math labels) with `status: needs_review` until confirmed; real user images live in `assets/real/` and declare source/status.

### 3. Export and run hard QA

```powershell
python scripts/fig_cli.py export <figure.drawio> --out exports --name <stem> --formats png,svg,pdf
python scripts/fig_cli.py check <project> --reexport --json-out _qa/check_report.json
```

Required hard evidence: XML parses, single page, IDs unique, refs resolve, edges have geometry, page size matches template, no vertex/edge out of bounds, no external images, embedded image count/assets expected, 2× asset resolution, fonts present (no silent fallback), exports exist at expected sizes (PNG 2× page, SVG width/height/viewBox, PDF single page), embedded editable XML (`-e`), and re-export consistency. Details in `references/qa-checklist.md`.

### 4. Visual QA (soft evidence, still mandatory before claiming done)

Read the actual exported PNG and local **crops** yourself (or hand to a human):

```powershell
python scripts/fig_cli.py visual compare reference/reference.jpg exports/<stem>.png --out _qa/compare.png
python scripts/fig_cli.py visual crops exports/<stem>.png --boxes _qa/boxes.json --out _qa/crops --scale 2
python scripts/fig_cli.py visual grid exports/<stem>.png --out _qa/grid.png --step 50 --scale 2
```

Inspect full page + each edited/dense region. Report defects with **bbox** and severity (`critical` / `major` / `minor`) plus preserve/revision decisions. Do not call a figure complete if you have not viewed the export.

### 5. Iterate with limits and rollback

- Only fix failed hard items with evidence; targeted changes only. Max **3** automatic repair rounds. Stop and report if still failing.
- Preserve the previous version (automatic `.figure_kit/history/` snapshot before each rebuild). If a hard check regresses, roll back via `FigureProject(...).rollback()` or restore the backup folder, then report.
- Visual taste edits need user confirmation; VLM/visual suggestions never alone gate delivery.

### 6. Deliver

Report: generated/edited summary; hard check results (`pass`/fail counts, report path); native object/text/image counts; what remains `illustrative`/`needs_review`/`unverified`; compare/crop paths; unresolved questions; manifest/README updated. Ensure `.figure_kit/history/` is understood as local version history and temporary `_work/`/`_qa/` crops are kept out of deliverables unless explicitly useful.

## References (load as needed)

- `references/drawio-pitfalls.md` — geometry, rotation, escaping, data URIs, export flags, determinism.
- `references/qa-checklist.md` — hard vs soft checks, statuses, iteration/rollback, delivery checklist.
- `references/edit-recipes.md` — minimal build script + recipes for text/color/position, formulas, data, real images, slot replacement, rollback.
