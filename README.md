# paper-figures

Self-contained tools for paper/report/PPT-grade structural, framework, mixed and template-transfer figures using editable draw.io sources, manifests and hard QA checks.

The repository contains three parts:

- **`figure-kit/`** — the shared Python library and CLI (not a skill on its own).
- **`skills/figure-redraw/`** — the `figure-redraw` agent skill (new figures, faithful redraws and micro-edits).
- **`skills/figure-compose/`** — the `figure-compose` agent skill (template transfer through three JSON contracts and confirmation gates).

Both skills bundle an identical copy of `figure-kit` under `scripts/figure_kit/`, so each skill directory can be copied into a project on its own.

> Scope boundary: this package builds structural/schematic diagrams and editable `.drawio` packages. It does not draw data charts, convert Mermaid or replace general diagram tools. It ships no datasets, real paper figures, third-party photos, fonts or third-party source code; the bundled examples and previews are synthetic and authored for this repository.

## Requirements

- Python 3.12+
- draw.io Desktop CLI for rendering PNG/SVG/PDF, XML normalize/layout and full acceptance. Set `DRAWIO_CLI` if it is not auto-detected.
- Optional Python packages: Pillow (visual crops/compare, raster `cover`), matplotlib (formula/asset SVG scripts), numpy (some asset scripts), pypdf (PDF inspection). `tkinter` is used for font probing when available.

The core library, schema validation and structural checks need only the Python standard library. Without draw.io, `doctor` reports `degraded` and you can generate `.drawio` plus run structural checks, but exports and full acceptance require draw.io.

## Repository layout

```text
figure-kit/
  figure_kit/              # authoritative Python package + JSON Schemas
  tests/                   # public, synthetic-fixture acceptance suite
skills/
  figure-redraw/           # SKILL.md, references/, scripts/, LICENSE
  figure-compose/          # SKILL.md, references/, scripts/, LICENSE
examples/
  minimal-api/             # smallest complete figure-kit project
  paper-framework/         # paper-style framework figure (figure-redraw)
  report-template/         # template transfer with contracts and gates (figure-compose)
docs/previews/             # curated synthetic previews (whitelisted PNGs)
scripts/
  sync-figure-kit.ps1      # sync / verify vendored copies
  build_examples.py        # build examples in a scratch directory; --previews refreshes docs/previews
integrations/opencode/
  paper-figures.example.json
  README.md
```

## Quick start

Run the CLI from the repository root:

```powershell
$env:PYTHONPATH = "figure-kit"
python -m figure_kit doctor
```

Or use a skill wrapper from its directory:

```powershell
cd skills\figure-redraw
python scripts\fig_cli.py doctor
```

To use a skill in a project, copy the whole skill directory into the skills folder your agent uses (for example `.opencode/skills/figure-redraw` and/or `.opencode/skills/figure-compose`). Keep `scripts/figure_kit/` and `LICENSE` inside the copied skill.

Typical pipeline with `figure-redraw`:

```powershell
python scripts/fig_cli.py export <figure.drawio> --out exports --name <stem> --formats png,svg,pdf
python scripts/fig_cli.py check <project> --reexport --json-out _qa/check_report.json
python scripts/fig_cli.py visual crops exports/<stem>.png --boxes _qa/boxes.json --out _qa/crops --scale 2
```

Typical gates with `figure-compose`:

```powershell
python scripts/compose_tools.py check-brief --brief reference/brief.md
python scripts/compose_tools.py validate --style contracts/style_tokens.json --layout contracts/layout_skeleton.json --content contracts/content.json --report review/contracts_report.json --write-accessibility
python scripts/compose_tools.py styleboard --style contracts/style_tokens.json --out out
python scripts/compose_tools.py wireframe --layout contracts/layout_skeleton.json --content contracts/content.json --out out
python scripts/compose_tools.py variants --style contracts/style_tokens.json --layout contracts/layout_skeleton.json --content contracts/content.json --out out
python scripts/compose_tools.py finalize --project . --variant v1
python scripts/fig_cli.py check . --reexport --json-out review/final_check.json
python scripts/compose_tools.py report --project . --variant v1 --visual-reviewed "<what you inspected>"
```

See `figure-kit/README.md` and each skill's `SKILL.md` for the full workflow.

## Examples

All examples are **synthetic and self-authored** (labels, values, formulas, icons and anchors are illustrative; confirmation gates are simulated where shown). They are not real publication figures. Generated outputs stay out of the source tree: `build_examples.py` builds each example in a scratch directory, and only the three curated previews in `docs/previews/` are committed.

| Example | Entry point | What it demonstrates |
|---|---|---|
| [`examples/minimal-api/`](examples/minimal-api/README.md) | `figure-kit` Python API | One small script: native cards, one embedded SVG icon, manifest, exports and hard checks (640 × 360) |
| [`examples/paper-framework/`](examples/paper-framework/README.md) | `figure-redraw` (`mode: new`) | Paper-style framework figure: rotated side labels, self-authored SVG icons, formula asset, data-driven mini chart/matrix, label overrides, hard QA + re-export (860 × 620) |
| [`examples/report-template/`](examples/report-template/README.md) | `figure-compose` | Brief gate, three JSON contracts, style board, wireframe, variants, defect evidence, finalize and quality report (960 × 540) |

Previews: [minimal-api](docs/previews/minimal-api.png) · [paper-framework](docs/previews/paper-framework.png) · [report-template](docs/previews/report-template.png)

![paper-framework example preview](docs/previews/paper-framework.png)

Build examples from the repository root (copies each example to a scratch directory first):

```powershell
python scripts/build_examples.py                     # all examples, fresh temp directory
python scripts/build_examples.py --only paper-framework
python scripts/build_examples.py --list

# refresh docs/previews/*.png after changing an example (needs the optional packages)
uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python scripts/build_examples.py --previews
```

Each example README lists expected artifacts and what to inspect. Example contribution rules (synthetic-only, no generated artifacts in `examples/`, only whitelisted previews) are in [`examples/README.md`](examples/README.md).

## Optional `paper-figures` integration example

`integrations/opencode/paper-figures.example.json` is an optional profile snippet for agent toolboxes that support skill profiles. It lists `figure-redraw` and `figure-compose` together with other skills that are **not included here**. See `integrations/opencode/README.md` before using it.

## Tests and contributing

Core/structural tests need only the standard library:

```powershell
python figure-kit/tests/run_core_tests.py
```

Full acceptance needs draw.io Desktop CLI and the optional Python packages. The recommended ephemeral runner is `uv`:

```powershell
uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python figure-kit/tests/run_all.py
```

Individual checks:

```powershell
python figure-kit/tests/run_public_hygiene.py --root .
python figure-kit/tests/run_examples_tests.py
pwsh scripts/sync-figure-kit.ps1 -Check
```

When changing `figure-kit/figure_kit/`, edit only the authoritative copy, then sync and verify both skill bundles:

```powershell
pwsh scripts/sync-figure-kit.ps1
pwsh scripts/sync-figure-kit.ps1 -Check
```

All tests generate their own synthetic fixtures in temporary directories, and the examples build in scratch directories. Do not add real datasets, reference figures, exported copies of reference figures, or content copied from other repositories. Read `PROVENANCE.md` and `examples/README.md` before contributing.

## License and provenance

MIT — see `LICENSE`. The same license is included in each skill directory. No third-party material is bundled; optional external tools are listed in `THIRD_PARTY_NOTICES.md`, and the per-directory origin ledger is in `PROVENANCE.md`.
