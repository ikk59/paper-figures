# Pitfalls & checks (figure-compose)

| Failure mode | Prevention / detection |
|---|---|
| Skipping the brief or inventing missing fields | Fill `references/brief-template.md`; if story/content/venue/references missing → ask. `content.confirmed_by_user` false → warning; don't finalize. |
| Inventing content/edges/data | `content.json` derives only from user brief/sources; claims need sources; data_slots with values require `source: illustrative` or `user_provided`; labels/edges not in content are prohibited. Validator errors on module/edge/slot refs not in contracts. |
| Style averaging / drift | Keep `source_refs` borrow/do-not-borrow + `do_not_borrow`; write preserve/revision list every round; check token values against board. |
| Mechanical color swapping | Map semantic roles (warning stays warning meaning; primary/secondary used consistently). Don't map by slot order. |
| Low contrast / grayscale collision | `validate --write-accessibility` computes WCAG ratios + pairwise ΔL*. Fix colors or role mapping before variants; badges choose highest-contrast text. Never rely on color alone. |
| Copying reference pixels/art/text | References are for abstract conventions only. Synthetic/illustrative anchors must be declared. No `<image>` data URIs from reference images in compose output; README citation `Style inspired by ...`. |
| Capacity overflow / forced fit | Validator warns on slot item/char/panel capacity; adjust geometry or cut content with user; never reduce below min readable size or overlap. |
| Gate skipping ("just render it") | Only skip gates on explicit user authorization ("直接出"); default order brief → style board → wireframe → 2–3 variants → select → refine → finalize. |
| Treating VLM review as gate | VLM/visual review is advisory (soft). Hard checks (`fig_cli.py check . --reexport`) must pass; defect evidence includes bbox + severity. |
| Wrong route | Data chart → a dedicated data-chart workflow; 1:1 redraw/micro-edit → `figure-redraw`; standard flowchart → a general draw.io workflow. |
| Paper figure reused as PPT | Separate canvas/template files; confirm PPT skeleton/tokens; don't scale one drawing to fake the other. |
| Arrows crossing nodes | Use orthogonal skeleton flow in gutters/between panels; validate visually with crops (`out/v*.png`, `out/wireframe.png`). The bundled router is intentionally small; rearrange geometry if blocked. |
| Hidden hard failures after "force" | `--force` only after manual `.drawio` edit; backup stays in `.figure_kit/history/`; rerun `check --reexport` after finalize. |
| Stale delivery | After finalize, confirm `figure_manifest.json` checks pass, README regenerated, exports embedded (`-e`), no temp crops inside package root (keep `out/`/`review/` as review artifacts; clean caches). |
