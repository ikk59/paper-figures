# Edit recipes & minimal build script (figure-redraw)

All edits go through **source files**; the `.drawio` is regenerated. If you edit `.drawio` manually in draw.io Desktop, a later scripted rebuild will be refused (by design); export your manual copy or re-run with `--force` (backup kept in `.figure_kit/history/`).

## Project layout

```text
<figure-project>/
  reference/          reference images (source noted; never embedded as figure pixels)
  data/               CSV/JSON data files; data-driven native shapes read these
  assets/             replaceable SVG/PNG/JPG assets
  assets/real/        user-provided real images + source README
  src/                build script, formula source (formulas.json), override files
  exports/            <stem>.png (2x), .svg, .pdf (+ optional compare)
  figure_manifest.json
  README.md
```

## Minimal build script skeleton

```python
from pathlib import Path
from figure_kit import DrawioBuilder, FigureProject, SourceModifiedError
from figure_kit.checks import run_checks, summarize_report
from figure_kit.export import export_diagram

ROOT = Path(__file__).resolve().parents[1]

def main(force: bool = False):
    drawio = ROOT / "fig.drawio"
    proj = FigureProject(ROOT)
    try:
        proj.prepare_build(drawio, force=force)        # guard + snapshot previous version
    except SourceModifiedError as exc:
        raise SystemExit(f"BUILD REFUSED: {exc}")

    b = DrawioBuilder(841, 870, diagram_id="fig", diagram_name="Fig", font_family="Times New Roman")
    b.text(60, 20, 300, 24, "Title & <escaped>", fs=14, bold=True)       # plain text by default
    b.rich_text(60, 50, 300, 40, "<b>Rich</b> label with <i>X</i><sub>1</sub>", fs=12)
    b.vtext(30, 200, 180, 26, "Rotated label", fs=12, bold=True)          # swapped pre-rotation geometry
    b.image(100, 100, 160, 100, "assets/icon.svg", fit="contain")          # or fit="cover"
    b.edge([(100, 60), (200, 60)], end="block", sw=1.2)
    b.rect(100, 200, 140, 44, fill="#F5F7FA", stroke="#24303C", rounded=True,
           value="Native card", id="card_key")

    manifest = proj.commit_build(
        b, drawio, figure_id="fig", title="Figure", mode="new", venue="pending_venue",
        data={"source": "none", "files": []}, formulas=[], template={"page_size": [841, 870], "export_scale": 2,
        "expected_formats": ["png", "svg", "pdf"], "fonts": ["Times New Roman"]},
        build_script=Path(__file__), purpose="...",
    )
    res = export_diagram(drawio, ROOT / "exports", basename="fig", formats=["png", "svg", "pdf"], scale=2, embed=True)
    proj.record_exports(res)
    report = run_checks(ROOT, proj.manifest, export_files=res["files"], run_reexport=True)
    proj.record_checks(report)
    print(summarize_report(report))
    return 0 if report["overall"] == "pass" else 1
```

The stand-alone acceptance tests under `figure-kit/tests/` build small synthetic figures in temporary directories and cover formulas, data-driven bars, embedded assets, slot overrides and README regeneration.

## Recipe 1 — text, color, position

- Edit the build script (or a labels/layout JSON consumed by it). Rebuild; do not hand-edit `.drawio` unless freezing manual GUI work.
- Label overrides are convenient for one-cell edits: keep a `src/labels.json` mapping (for example `{"Old label": "New label"}`) and wrap matching labels in your own build script.
- Keep ID hints semantic (explicit `id=` or label-derived); avoid duplicate IDs.

## Recipe 2 — formula symbol

- Store formula strings in `src/formulas.json` (id, source, width/height/fontsize, status, note), render each formula to `assets/formula_<id>.svg` with matplotlib mathtext, and embed it as a `contain` image.
- Change the source string, keep `status: needs_review` until a human verifies it against the source material. Rebuild rerenders the asset; check local crop (`visual crops`) for clipping/wrapping; if too wide, reduce `fontsize` or split the equation.
- Deterministic rendering: omit date metadata and fix `svg.hashsalt` so rebuilds stay byte-stable.
- Alternative for native math labels: keep draw.io math typesetting enabled (`math=1`) and store LaTeX in a text cell; still flag `needs_review`.

## Recipe 3 — data-driven small charts/matrices

- Put values in `data/*.json` (or CSV parsed by the script). Native shapes are generated from data: bar widths from values, matrix cell fills from categorical indices, etc.
- Mark manifest `data.source = "illustrative"` when values are placeholders; record transform formulas/notes. When user provides real data, use `source: "user_provided"` and checksums.
- For example, store bar `values`, `max_width` and row `ys` in a JSON file and compute each native bar width from its value.

## Recipe 4 — replace an image slot / real photo

1. Put the real file in `assets/real/` and add a line to `assets/real/README.md` (source, license, status).
2. Add a slot override in `src/slot_overrides.json`, for example:
   ```json
   {"slot_asset.svg": {"file": "assets/real/replacement.png", "fit": "cover",
     "source": "user-provided image, described by the user", "status": "user_provided",
     "mockup": false, "user_provided": true}}
   ```
3. Rebuild. `fit="cover"` center-crops without stretching (preferred for photos); `contain` letterboxes icons/formulas. Check `asset_min_resolution` (natural/cropped pixels ≥ 2× slot), MIME (`image/png` crop for raster cover; JPEG contain keeps `image/jpeg`), and manifest asset entry (`path`, `sha256`, `source`, `user_provided`, `min_resolution_ok`).
4. The slot's object id can change with the asset name; update anything referencing the old id. We do not promise cutout/retouch/generative watermark removal.

## Recipe 5 — rebuild, protect, rollback

```powershell
python src/build_<fig>.py                 # refuses if .drawio was hand-edited (non-zero exit)
python src/build_<fig>.py --force         # overwrite manually edited file; snapshot kept first
```

- Snapshots: `.figure_kit/history/<utc-timestamp>/files/...` + `meta.json`.
- Roll back: `FigureProject(project_root).rollback()` restores latest snapshot's files/manifest; exports are included in snapshots.
- Update manifest + README via `commit_build`, `record_exports`, `record_checks`, `write_readme`; README must show changed overrides/formulas/data/asset tables.

## Recipe 6 — micro-edit acceptance example

`figure-kit/tests/run_micro_edit_tests.py` builds a synthetic figure in a temp dir and applies label, image-slot, formula and data edits in one revision; then it rebuilds, crops edited regions, runs full + re-export checks, verifies manifest/README updates, and checks rollback. Run it when changing `figure-kit`.
