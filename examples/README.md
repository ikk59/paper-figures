# Examples

All examples are **synthetic and self-authored** for the `paper-figures` repository: labels, data values, formulas, icons, palette/layout/symbol anchors and confirmation-gate logs are illustrative and do not come from any real paper, dataset or service. They are not real publication figures.

Generated outputs are never written into the source tree. `scripts/build_examples.py` copies each example to a scratch directory, builds it there and optionally refreshes the curated previews in `docs/previews/`.

## Index

| Example | Entry point | Demonstrates | Page |
|---|---|---|---|
| [`minimal-api`](minimal-api/README.md) | `figure-kit` Python API | Smallest complete project: native cards, one embedded SVG icon, manifest, exports, hard checks | 640 × 360 |
| [`paper-framework`](paper-framework/README.md) | `figure-redraw` (`mode: new`) | Paper-style framework figure: native objects, `vtext` side labels, self-authored SVG icons, formula asset, data-driven mini chart/matrix, label overrides, hard QA + re-export | 860 × 620 |
| [`report-template`](report-template/README.md) | `figure-compose` | Brief gate, three JSON contracts, style board, wireframe, three variants, bbox defect evidence, finalize, quality report | 960 × 540 (16:9) |

Curated previews: [minimal-api](../docs/previews/minimal-api.png) · [paper-framework](../docs/previews/paper-framework.png) · [report-template](../docs/previews/report-template.png)

## Run

From the repository root:

```powershell
# all examples into a fresh temp directory (draw.io Desktop CLI required)
python scripts/build_examples.py

# one example, optional explicit scratch directory
python scripts/build_examples.py --only paper-framework --out "$env:TEMP\paper-figures-examples"

# rebuild and refresh docs/previews/<id>.png (run from repository root)
uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python scripts/build_examples.py --previews

# list available examples
python scripts/build_examples.py --list
```

Requirements:

- Python 3.12+; `paper-framework` needs `matplotlib` for the formula SVG; `report-template` needs `Pillow`; `pypdf` improves PDF re-export checks. The `uv run` line above provides all optional packages.
- draw.io Desktop CLI for rendering PNG/SVG/PDF and full checks (`doctor` reports `degraded` without it; structure generation still works).

## Rules for example contributions

- Keep every example synthetic and original; no reference paper figures, screenshots, external icons or copied text (`PROVENANCE.md`).
- Keep generated artifacts out of the repository: no `.drawio`, `.png`, `.pdf`, `figure_manifest.json`, `exports/` or `out/` under `examples/`. The only committed binary files are the three whitelisted previews in `docs/previews/`.
- Label illustrative content in the example README and mark illustrative data/formulas with the status vocabulary (`illustrative`, `needs_review`).
