# figure-kit

Shared Python library and CLI used by the `figure-redraw` and `figure-compose` skills. It is **not a skill** (no `SKILL.md`, never triggers on its own). It does not draw data charts, convert Mermaid, or provide a general auto-layout engine.

- Authoritative source: `figure-kit/figure_kit/`
- Vendored copies (byte-identical, synced by `scripts/sync-figure-kit.ps1`):
  - `skills/figure-redraw/scripts/figure_kit/`
  - `skills/figure-compose/scripts/figure_kit/`
- Why vendored: each skill directory is self-contained when copied into a project.
- Version: see `figure_kit/__init__.py` (`__version__`).
- Runtime: Python 3.12+ (standard library for builder, manifest, structure checks, schemas and contract validation).
- Optional: draw.io Desktop CLI (rendering, layout, normalize), Pillow (visual crops/compare/grid and raster `cover`), matplotlib (formula/asset scripts), numpy (some asset scripts), pypdf (PDF inspection/content-stream re-export check; a regex fallback exists), tkinter (installed-font probing).

## Feature map

| Area | Where | Notes |
|---|---|---|
| Draw.io builder | `figure_kit/builder.py` (`DrawioBuilder`) | Native text, shapes, ellipses, edges, arrows, badges, images and groups; readable IDs; plain text escaped by default, `html=True`/`rich_text` for trusted markup; object registry for manifests. |
| Rotated text | `builder.vtext` | Swaps width/height before `rotation=270` so long labels do not blow page bounds. |
| Embedded images | `builder.image` | SVG/PNG/JPG data URIs with MIME; `fit="contain"` letterboxes, `fit="cover"` center-crops (SVG viewBox or Pillow raster to PNG); 2x minimum-resolution check; asset provenance metadata. |
| Manifest and protection | `manifest.py` (`FigureProject`) | `figure_manifest.json` fields; SHA-256 of drawio/data/assets/exports/contracts; refuses overwrite when `.drawio` differs from `last_generated_drawio_sha256` unless `force=True`; snapshots previous drawio/manifest/exports in `.figure_kit/history/<ts>/`; `rollback()`. |
| Export and hard QA | `export.py`, `checks.py` | draw.io wrapper: PNG `--size page -s 2`, SVG `--embed-svg-fonts true`, PDF `--crop`, `-e`, `--normalize`, `--layout`, `-u`; structure/spec/artifact/editability checks; JSON plus human summary; non-zero on hard failure; `doctor` degrades to structural-only if CLI is missing. |
| Visual QA | `visual.py` | 2x page-space crops (`crop_regions`), side-by-side compare (`side_by_side`), grid overlay (`overlay_grid`) — requires Pillow. |
| Diagram presets | `presets.py` | Structural defaults only (paper/PPT fonts, 16:9 safe margin, export defaults, status enum). No data-chart styles. |
| Contract validation | `contracts.py`, `schemas/` | JSON Schema plus consistency checks for `style_tokens.json`, `layout_skeleton.json`, `content.json` (refs, exact labels, capacity warnings, accessibility contrast/grayscale); optional manifest schema. |
| Boundaries | — | No data-chart rendering, no Mermaid conversion, no general auto-layout beyond the thin `draw.io --layout` wrapper, no network calls, no MCP. |

## CLI

Inside a project where a skill was copied (`.opencode/skills/<skill>/scripts/`), use its thin wrapper. From this repository use `python -m figure_kit` with `PYTHONPATH=figure-kit`:

```powershell
# from repository root
$env:PYTHONPATH = "figure-kit"
python -m figure_kit doctor
python -m figure_kit export <in.drawio> --out exports --name <stem> --formats png,svg,pdf
python -m figure_kit check <project> --reexport --json-out _qa/check_report.json
python -m figure_kit normalize <in.drawio> [--out out.drawio]
python -m figure_kit layout <in.drawio> --layout verticalFlow [--out out.drawio]
python -m figure_kit visual crops exports/<stem>.png --boxes _qa/boxes.json --out _qa/crops --scale 2
python -m figure_kit visual compare reference/reference.jpg exports/<stem>.png --out _qa/compare.png
python -m figure_kit visual grid exports/<stem>.png --out _qa/grid.png --step 50 --scale 2
python -m figure_kit contracts validate --style ... --layout ... --content ... --report ... --write-accessibility
python -m figure_kit contracts styleboard --style ... --out out
python -m figure_kit contracts wireframe --layout ... --content ... --out out
```

`check` exit code: 0 pass, 1 hard failure/missing manifest, 2 missing manifest argument. `--update-manifest` writes the check report into `figure_manifest.json`; `--visual-reviewed` only records the soft visual item and should be used only after actually inspecting exports/crops. `doctor` prints `status: ok|degraded` plus dependency hints; set `DRAWIO_CLI` to override the draw.io path.

## Python API sketch

```python
from pathlib import Path
from figure_kit import DrawioBuilder, FigureProject, SourceModifiedError
from figure_kit.checks import run_checks, summarize_report
from figure_kit.export import export_diagram

root = Path("my-figure")
root.mkdir(exist_ok=True)
drawio = root / "figure.drawio"
proj = FigureProject(root)
try:
    proj.prepare_build(drawio)              # guard + snapshot previous version
except SourceModifiedError as exc:
    raise SystemExit(exc)

b = DrawioBuilder(841, 870, diagram_id="fig", diagram_name="Fig", font_family="Times New Roman")
b.text(60, 20, 240, 24, "Title & escaped <text>", fs=14, bold=True)
b.vtext(30, 200, 160, 24, "Rotated label")
b.edge([(80, 60), (300, 60)], end="block")

proj.commit_build(
    b, drawio, figure_id="fig", title="My Figure", mode="new", venue="pending_venue",
    data={"source": "none", "files": []}, formulas=[],
    template={"page_size": [841, 870], "export_scale": 2, "expected_formats": ["png", "svg", "pdf"],
              "fonts": ["Times New Roman"]},
    build_script=Path(__file__),
)
res = export_diagram(drawio, root / "exports", basename="figure", formats=["png", "svg", "pdf"], scale=2, embed=True)
proj.record_exports(res)
report = run_checks(root, proj.manifest, export_files=res["files"], run_reexport=True)
proj.record_checks(report)
print(summarize_report(report))
```

For a complete build-script pattern (including data-driven bars, formula assets, label overrides and image-slot replacement), see `skills/figure-redraw/references/edit-recipes.md` and `figure-kit/tests/run_micro_edit_tests.py`.

`FigureProject.prepare_build(drawio, force=False)` snapshots existing drawio/manifest/exports to `.figure_kit/history/<timestamp>/files/...`; `rollback()` restores the newest snapshot (or a passed backup path).

## Manifest (`figure_manifest.json`)

Fields include identity/timestamps, `mode`, `source_of_truth`, `checksums` (`drawio`, `last_generated_drawio_sha256`, `files` map), `objects[]` (id/type/source/bbox/status plus asset/fit/resolution details), `data` (source/transform/sha256/files), `formulas[]`, `assets[]`, `styles`/`layout`/`content` refs, `venue`, `checks` (validator version/time/overall/items), `tools`, plus `exports[]` and `template`.

- `mode`: `redraw` / `new` / `compose` / `edit`.
- Status vocabulary: `verified`, `user_provided`, `illustrative`, `needs_review`, `unverified`, `pending_venue`.
- `data.source`: `user_provided` / `illustrative` / `none`.
- `expected_image_cells` counts embedded image objects (a repeated asset counts at each use); `expected_assets` counts unique embedded payloads/assets.
- draw.io `--size page -s 2` PNG adds a 1-px page border at 1x, so expected size is `(page + 1) * scale` unless `expected_png_size` is set.

## Doctor / degraded mode

`doctor` probes `DRAWIO_CLI`, common install paths, PATH (`drawio`/`draw.io`), optional Python packages and installed fonts. Missing draw.io CLI gives `status: degraded`: builder and structural checks still work; rendering/layout/normalize/reexport checks cannot run and visual verification is unavailable. Missing fonts fail `fonts_installed`; missing tkinter reports `skip` (not silent pass). Missing Pillow disables crops/compare and raster `cover` with actionable errors.

## Tests / acceptance

Core tests need only Python 3.12:

```powershell
python figure-kit/tests/run_core_tests.py
```

Full acceptance needs Python 3.12 with Pillow, matplotlib, numpy and pypdf plus draw.io Desktop CLI. The recommended ephemeral runner is `uv`:

```powershell
uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python figure-kit/tests/run_export_tests.py
uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python figure-kit/tests/run_micro_edit_tests.py
uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python figure-kit/tests/run_compose_tests.py
uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python figure-kit/tests/run_standalone_skill_tests.py
python figure-kit/tests/run_public_hygiene.py --root .
pwsh scripts/sync-figure-kit.ps1 -Check

# one-shot full suite
uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python figure-kit/tests/run_all.py
```

What the suite covers:

- `run_core_tests.py` — builder/vtext/escaping/group IDs, manifest guard/backup/rollback, contracts validation/accessibility/capacity, routing, vendor hash identity and required package files. No third-party packages required.
- `run_export_tests.py` — synthetic figure with native shapes, embedded SVG/PNG, PNG/SVG/PDF export, full hard checks and re-export consistency, visual crops/compare/grid, normalize/layout smoke tests, tamper refusal and forced backup.
- `run_micro_edit_tests.py` — synthetic project built from source files; label override, image-slot replacement (`fit=cover`), formula source update and data-driven bar values; rebuild, crops, full checks, README/manifest updates and rollback.
- `run_compose_tests.py` — synthetic fixture covering brief gate, contract validation, style board, wireframe, three variants, defects/preserve-revision evidence, finalize and quality report.
- `run_standalone_skill_tests.py` — copies each skill directory to a temp location with no repository `PYTHONPATH`, checks `LICENSE` and vendored `figure_kit`, runs doctor and a compose finalize + check flow using only the copied skill.
- `run_examples_tests.py` — builds the three synthetic examples through `scripts/build_examples.py` in a temp directory and validates manifests, checks, contracts and the report-template quality report.
- `run_public_hygiene.py` — rejects binary/generated artifacts (except the three whitelisted `docs/previews/*.png`), private paths, internal references, stray licenses and unexpected skills/examples/generated example artifacts.

All fixtures are synthetic and created in temporary directories. Full acceptance is not satisfied when draw.io is missing; in that case only the core/structural tier can be claimed.

## Boundaries and design notes

- No data charts, no `.mplstyle`/publisher profiles, no Mermaid converter, no general auto-layout; generic structural diagrams belong to dedicated draw.io workflows.
- `figure-kit` does not call any network service. `uv`/draw.io Desktop may touch local caches only during setup.
- `layout`/`normalize` wrappers only invoke the local CLI; they do not emulate ELK.
- Routing helper (`routing.py`) is a small orthogonal router for simple stacked/gutter cases, not a general obstacle-avoidance engine.
- Image `cover` for raster requires Pillow and re-encodes the cropped slot as PNG; original asset and its provenance SHA-256 are kept separately.
- Re-export equivalence: PNG byte-identical; SVG normalized random ids; PDF page count/MediaBox/content-stream hash (pypdf when available, otherwise fallback).

## Related

- `skills/figure-redraw/SKILL.md` — modes (new/redraw/edit), routing, QA gates.
- `skills/figure-compose/SKILL.md` — three contracts, confirmation gates, template transfer.
- `LICENSE`, `THIRD_PARTY_NOTICES.md`, `PROVENANCE.md` — licensing, external tools and origin ledger.
