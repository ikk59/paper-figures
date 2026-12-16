# QA checklist (figure-redraw)

## Hard gates (programmatic; all must pass)

| Category | Check IDs in `figure-kit` | Notes |
|---|---|---|
| Execute/export | `export_*_exists`, `export_*_parse`, `embedded_diagram_png`, `embedded_diagram_png_svg` | draw.io CLI present; exports generated without error; editable XML embedded (`-e`). |
| Structure | `xml_parse`, `single_page`, `ids_unique`, `refs_valid`, `edge_geometry` | one diagram; parent/source/target resolve; every edge has geometry/endpoints. |
| Geometry | `no_out_of_bounds`, `edges_within_page`, `page_size_matches_template` | visible vertices/labels and edge points inside page; rotation-aware. |
| Assets | `no_external_images`, `embedded_images_valid`, `image_cells_count`, `embedded_assets_count`, `asset_min_resolution` | no URLs/file paths; data URIs valid; expected counts; raster ≥ 2× slot size (SVG vector). |
| Spec | `export_png_dimensions`, `export_svg_dimensions`, `export_svg_no_external_refs`, `export_pdf_page` | PNG 2× page (+ draw.io 1px page border), SVG width/height/viewBox, PDF single page (optionally expected pt). |
| Editability | `editable_structure`, `fonts_installed` | counts of native shapes/text/images/edges; no full-image substitute; no missing fonts. |
| Re-export | `reexport_png_identical`, `reexport_svg_equivalent`, `reexport_pdf_equivalent` | same source twice: PNG bytes, normalized SVG, PDF pages/content stream. |

`python scripts/fig_cli.py check <project> --reexport --json-out _qa/check_report.json` exits non-zero on any hard failure. Hard failures block delivery.

## Status vocabulary (manifest)

`verified` (checked), `user_provided`, `illustrative` (illustrative data/original mock-up), `needs_review` (e.g. inferred formula), `unverified`, `pending_venue` (journal/template undecided). Do not upgrade a status without evidence.

## Soft review (advisory evidence, never the sole gate)

- `visual_review` is recorded only after a human/AI actually looks at the full export and local crops. Use `visual compare` (reference vs redraw), `visual crops` (dense/edited regions), `visual grid` for bbox debugging.
- Defect notes need **bbox** in page coordinates, severity `critical` / `major` / `minor`, and a preserve/revision decision. VLM/visual scores are advisory; never present them as an acceptance certificate.
- Check: overlaps/clipping, readability at final placed size, arrow/flow logic, exact labels, legend/caption completeness, watermarks removed, inferred items flagged.

## Iteration & rollback

1. Fix only failed items / evidenced defects; keep changes targeted.
2. Automatic repair cap: **3 rounds**. Record what changed; stop and report if still failing.
3. Each rebuild snapshots previous `.drawio` + manifest + exports in `.figure_kit/history/`. If a hard check regresses, roll back (`FigureProject.rollback()`) and record it.
4. Never hide a failing hard check by loosening thresholds or deleting the check. Template changes (page size, expected counts) must reflect the real intended figure.

## Degraded mode

- No draw.io CLI → `doctor` says `degraded`; `.drawio` can still be generated and structurally checked, but mark `unrendered / visual verification unavailable`; no false "done".
- No Pillow → crops/compare/grid and raster cover unavailable; record gap, don't claim visual coverage.
- Missing fonts → fix/choose installed fallback explicitly; never silent fallback.

## Delivery checklist

- [ ] `figure_manifest.json` present, `checks.overall == pass`, hard failures 0.
- [ ] Deliverables: `.drawio`, `exports/*.png|svg|pdf`, `figure_manifest.json`, `README.md`, source/data/assets/formula files.
- [ ] Native object/text/image counts recorded; no full-figure raster.
- [ ] Data/formula/asset statuses documented; illustrative/unverified/needs_review items explicit in README and final report.
- [ ] No `.venv`, caches or temp crops in delivered project (use `_qa/` or temp).
- [ ] Source protection verified if `.drawio` was manually modified; backup understood.
- [ ] `figure-kit` vendored copies hash-identical to authoritative source (`scripts/sync-figure-kit.ps1 -Check`).
