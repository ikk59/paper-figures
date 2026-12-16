# -*- coding: utf-8 -*-
"""Synthetic micro-edit acceptance test (label, image slot, formula, data).

Requires draw.io Desktop CLI, Pillow, matplotlib and pypdf. Run via:
    uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python figure-kit/tests/run_micro_edit_tests.py
"""
from __future__ import annotations

import os as _os
import sys as _sys

_os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
_sys.dont_write_bytecode = True

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
KIT_ROOT = TESTS_DIR.parent
sys.path.insert(0, str(KIT_ROOT))
sys.path.insert(0, str(TESTS_DIR))

import _support  # noqa: E402
from figure_kit.builder import sha256_file  # noqa: E402
from figure_kit.checks import DrawioDoc, run_checks  # noqa: E402
from figure_kit.export import doctor  # noqa: E402
from figure_kit.manifest import FigureProject  # noqa: E402
from figure_kit.visual import crop_regions  # noqa: E402

FAILS: list[str] = []
NOTES: dict = {}


def check(cond: bool, msg: str) -> None:
    if not cond:
        FAILS.append(msg)


BUILD_SCRIPT = r'''# -*- coding: utf-8 -*-
"""Synthetic micro-edit build script authored for this test suite."""
from __future__ import annotations

import json
import os
from pathlib import Path

from figure_kit import DrawioBuilder, FigureProject, SourceModifiedError
from figure_kit.checks import run_checks, summarize_report
from figure_kit.export import export_diagram

ROOT = Path(__file__).resolve().parents[1]
FONT = os.environ.get("FIGURE_KIT_TEST_FONT", "Arial")


def load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def render_formula(src: str, dest: Path, width: float, height: float, fontsize: float) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["svg.hashsalt"] = "figure-kit-synthetic-formula"
    fig = plt.figure(figsize=(width / 72.0, height / 72.0), dpi=72)
    fig.patch.set_alpha(0.0)
    fig.text(0.5, 0.5, f"${src}$", ha="center", va="center", fontsize=fontsize, color="#222B33")
    dest.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(dest, format="svg", transparent=True, metadata={"Date": None})
    plt.close(fig)


def main(force: bool = False) -> int:
    labels = load("src/labels.json")
    overrides_cfg = load("src/slot_overrides.json")
    formulas = load("src/formulas.json")
    bars = load("data/bars.json")
    L = lambda raw: labels.get(raw, raw)

    for f in formulas:
        render_formula(f["source"], ROOT / "assets" / f"formula_{f['id']}.svg",
                       float(f.get("width", 220)), float(f.get("height", 54)), float(f.get("fontsize", 14)))

    drawio = ROOT / "figure.drawio"
    proj = FigureProject(ROOT)
    try:
        proj.prepare_build(drawio, force=force)
    except SourceModifiedError as exc:
        print(f"BUILD REFUSED: {exc}")
        return 3

    b = DrawioBuilder(640, 360, diagram_id="synthetic-micro", diagram_name="Synthetic micro edit", font_family=FONT)
    b.text(40, 22, 560, 34, L("Draft title"), fs=20, bold=True, id="title_main")
    f = formulas[0]
    b.image(48, 80, 220, 54, ROOT / "assets" / f"formula_{f['id']}.svg", fit="contain",
            name=f"formula_{f['id']}.svg", source=f"formula_{f['id']}.json (synthetic test formula)",
            status=f["status"], mockup=False, id="img_formula")
    b.rect(330, 80, 250, 54, fill="#EEF3F8", stroke="#17324D", sw=1.2, rounded=True, arc=10,
           value="Synthetic pipeline", fs=13, id="card_body")
    b.text(400, 194, 180, 20, "Output bars", fs=12, bold=True, id="label_bars")
    vals = [float(v) for v in bars["values"]]
    for i, v in enumerate(vals):
        width = max(2.0, float(bars["max_width"]) * v)
        b.rect(float(bars["x"]), float(bars["y"]) + i * (float(bars["row_h"]) + float(bars["gap"])),
               width, float(bars["row_h"]), fill="#A45A00", stroke="none", sw=0, rounded=False, id=f"bar_{i + 1}")
    slot = overrides_cfg.get("placeholder.svg") or {}
    asset_rel = slot.get("file", "assets/placeholder.svg")
    b.image(48, 228, 120, 60, ROOT / asset_rel, fit=slot.get("fit", "contain"),
            name=Path(asset_rel).name, id="img_slot", source=slot.get("source", "synthetic vector placeholder"),
            status=slot.get("status", "illustrative"), mockup=slot.get("mockup", True),
            user_provided=slot.get("user_provided", False))
    b.edge([(455, 140), (455, 186)], end="block", sw=1.2, id="edge_flow")

    template = {
        "page_size": [640, 360], "export_scale": 2, "expected_formats": ["png", "svg", "pdf"],
        "expected_image_cells": 2, "expected_assets": 2, "fonts": [FONT],
    }
    manifest = proj.commit_build(
        b, drawio, figure_id="synthetic-micro", title=L("Draft title"), mode="edit", venue="tests",
        data={"source": "illustrative", "files": ["data/bars.json"],
              "transform": [f"bar width = value * max_width; values: {vals}"]},
        formulas=[{"id": f["id"], "source": f["source"], "status": f["status"], "note": f.get("note", "")} for f in formulas],
        template=template, build_script=Path(__file__), purpose="Synthetic micro-edit acceptance figure.",
    )
    res = export_diagram(drawio, ROOT / "exports", basename="figure", formats=["png", "svg", "pdf"],
                         scale=2, embed=True, embed_svg_fonts=True)
    proj.record_exports(res)
    report = run_checks(ROOT, proj.manifest, export_files=res["files"], run_reexport=True)
    proj.record_checks(report)
    proj.write_readme(
        purpose="Synthetic figure built in a temporary directory for micro-edit tests.",
        boundary=["All labels, data values, formulas and assets are synthetic test inputs."],
        citation="Synthetic test figure authored by this repository's tests.",
        acceptance_commands=["python src/build.py"],
        build_command="python src/build.py",
        overrides=[
            {"kind": "label", "target": "title_main", "value": L("Draft title"), "note": "src/labels.json"},
            {"kind": "formula", "target": f["id"], "value": f["source"], "note": "src/formulas.json"},
        ],
    )
    print(summarize_report(report))
    print(f"WROTE {drawio}")
    return 0 if report["overall"] == "pass" else 1


if __name__ == "__main__":
    import sys
    raise SystemExit(main("--force" in sys.argv[1:]))
'''

PLACEHOLDER_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="240" height="120" viewBox="0 0 240 120">'
    '<rect x="4" y="4" width="232" height="112" rx="12" fill="#E7EEF5" stroke="#17324D" stroke-width="4"/>'
    '<rect x="38" y="34" width="164" height="18" rx="6" fill="#17324D"/>'
    '<rect x="38" y="66" width="112" height="14" rx="5" fill="#A45A00"/>'
    '</svg>\n'
)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_json(path: Path, data) -> None:
    _write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def main() -> int:
    info = doctor()
    NOTES["doctor_status"] = info["status"]
    for mod in ("PIL", "matplotlib", "pypdf"):
        if not info["dependencies"].get(mod, {}).get("present"):
            FAILS.append(f"required optional package missing: {mod}")
    if info["status"] != "ok":
        FAILS.append("draw.io Desktop CLI is required for micro-edit tests")
    if FAILS:
        print(json.dumps({"ok": False, "test": "micro_edit", "failures": FAILS, "notes": NOTES}, ensure_ascii=False, indent=2))
        return 1

    work = Path(tempfile.mkdtemp(prefix="figure-kit-microedit-"))
    _write(work / "src" / "build.py", BUILD_SCRIPT)
    _write_json(work / "src" / "labels.json", {})
    _write_json(work / "src" / "slot_overrides.json", {})
    _write_json(work / "src" / "formulas.json", [
        {"id": "eq1", "source": "y = x^2 + 1", "width": 220, "height": 54, "fontsize": 14,
         "status": "needs_review", "note": "Synthetic formula authored for this test."}
    ])
    _write_json(work / "data" / "bars.json", {
        "values": [0.8, 0.45, 0.6], "x": 400, "y": 220, "max_width": 150, "row_h": 18, "gap": 10,
    })
    _write(work / "assets" / "placeholder.svg", PLACEHOLDER_SVG)

    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(KIT_ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["FIGURE_KIT_TEST_FONT"] = _support.pick_font()

    def run_build(*extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(work / "src" / "build.py"), *extra], cwd=str(work),
                              env=env, capture_output=True, text=True, timeout=300)

    r = run_build()
    check(r.returncode == 0, f"baseline build failed (exit {r.returncode}): {r.stdout[-600:]} {r.stderr[-600:]}")
    if FAILS:
        print(json.dumps({"ok": False, "test": "micro_edit", "failures": FAILS, "notes": NOTES,
                          "temp_dir": str(work)}, ensure_ascii=False, indent=2))
        return 1

    base_manifest = json.loads((work / "figure_manifest.json").read_text(encoding="utf-8"))
    base_drawio_hash = base_manifest["checksums"]["drawio"]
    base_data_hash = base_manifest["data"]["sha256"]
    formula_hash_before = sha256_file(work / "assets" / "formula_eq1.svg")
    doc_before = DrawioDoc(work / "figure.drawio")
    widths_before = {c["id"]: round(c["geometry"]["width"], 2) for c in doc_before.cells
                     if (c["id"] or "").startswith("bar_")}
    NOTES["baseline_bars"] = widths_before
    check(len(widths_before) == 3, f"expected 3 baseline bars, got {len(widths_before)}")

    # ---- revision edits: all through source files, never by hand-editing .drawio
    from PIL import Image, ImageDraw
    replacement = work / "assets" / "real" / "replacement.png"
    replacement.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (800, 400), "#EDF2F6")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([16, 16, 784, 384], radius=24, outline="#17324D", width=10, fill="#F8FAFC")
    d.rectangle([60, 90, 330, 310], fill="#17324D")
    d.rectangle([390, 100, 720, 170], fill="#A45A00")
    d.rectangle([390, 220, 650, 290], fill="#222B33")
    im.save(replacement, format="PNG")

    _write_json(work / "src" / "labels.json", {"Draft title": "Revised title"})
    _write_json(work / "src" / "slot_overrides.json", {
        "placeholder.svg": {
            "file": "assets/real/replacement.png", "fit": "cover",
            "source": "synthetic replacement authored by the micro-edit test",
            "status": "illustrative", "mockup": False, "user_provided": False,
        }
    })
    formulas = json.loads((work / "src" / "formulas.json").read_text(encoding="utf-8"))
    formulas[0]["source"] = "y = x^3 + 1"
    formulas[0]["note"] = "Synthetic formula revised by the micro-edit test; status remains needs_review."
    _write_json(work / "src" / "formulas.json", formulas)
    _write_json(work / "data" / "bars.json", {
        "values": [0.25, 0.95, 0.55], "x": 400, "y": 220, "max_width": 150, "row_h": 18, "gap": 10,
    })

    r2 = run_build()
    check(r2.returncode == 0, f"micro-edit rebuild failed (exit {r2.returncode}): {r2.stdout[-700:]} {r2.stderr[-700:]}")
    if r2.returncode != 0:
        print(json.dumps({"ok": False, "test": "micro_edit", "failures": FAILS, "notes": NOTES,
                          "temp_dir": str(work)}, ensure_ascii=False, indent=2))
        return 1

    manifest = json.loads((work / "figure_manifest.json").read_text(encoding="utf-8"))
    readme = (work / "README.md").read_text(encoding="utf-8")
    check(manifest["checks"]["overall"] == "pass" and manifest["checks"]["hard_failures"] == 0,
          "micro-edit build hard checks failed")
    check(manifest["checksums"]["drawio"] != base_drawio_hash, "drawio checksum did not change")
    check(manifest["data"]["sha256"] != base_data_hash, "data checksum did not change")
    assets = {a["name"]: a for a in manifest["assets"]}
    check("replacement.png" in assets and "placeholder.svg" not in assets,
          f"slot override asset list not updated: {sorted(assets)}")
    if "replacement.png" in assets:
        a = assets["replacement.png"]
        check(a.get("mime") == "image/png" and a.get("type") == "png", "replacement asset MIME/type not png")
        check(a.get("fit_modes") == ["cover"], f"replacement fit modes unexpected: {a.get('fit_modes')}")
        check(a.get("min_resolution_ok") is True, "replacement resolution check failed")
    formula = next(f for f in manifest["formulas"] if f["id"] == "eq1")
    check("x^3" in formula["source"] and formula["status"] == "needs_review", "formula manifest source/status wrong")
    check(sha256_file(work / "assets" / "formula_eq1.svg") != formula_hash_before, "formula SVG was not re-rendered")

    doc = DrawioDoc(work / "figure.drawio")
    values = " ".join(c["value"] for c in doc.cells)
    check("Revised title" in values and "Draft title" not in values, "label override not reflected in drawio")
    widths_after = {c["id"]: round(c["geometry"]["width"], 2) for c in doc.cells
                    if (c["id"] or "").startswith("bar_")}
    NOTES["edited_bars"] = widths_after
    check(len(widths_after) == 3 and widths_after != widths_before, "data-driven bars did not change geometry")
    check(any("image=data:image/png," in c["style"] for c in doc.cells), "replacement PNG not embedded in drawio")
    for needle in ("Revised title", "replacement.png", "x^3 + 1", "0.25, 0.95, 0.55"):
        check(needle in readme, f"README was not updated with '{needle}'")

    boxes = [
        {"id": "title", "bbox": [36, 18, 568, 44]},
        {"id": "formula", "bbox": [44, 76, 230, 62]},
        {"id": "asset", "bbox": [44, 224, 130, 70]},
        {"id": "bars", "bbox": [392, 190, 180, 120]},
    ]
    crops = crop_regions(work / "exports" / "figure.png", boxes, work / "_qa" / "crops", scale=2.0)
    check(len(crops) == 4 and all(Path(c["path"]).is_file() for c in crops), "edit crops missing")
    NOTES["crops"] = [c["path"] for c in crops]

    report = run_checks(work, manifest, run_reexport=True)
    check(report["overall"] == "pass" and report.get("hard_failures", 0) == 0,
          f"post-edit hard checks failed: {report.get('hard_failures')}")
    proj = FigureProject(work)
    proj.record_checks(report)

    backups = proj.backups()
    check(len(backups) >= 1, "no backup created before rebuild")
    if backups:
        old = FigureProject(work)
        old.rollback(backups[-1])
        restored = json.loads((work / "figure_manifest.json").read_text(encoding="utf-8"))
        check(restored["checksums"]["drawio"] == base_drawio_hash, "rollback did not restore baseline drawio hash")
        restored_values = " ".join(c["value"] for c in DrawioDoc(work / "figure.drawio").cells)
        check("Draft title" in restored_values, "rollback did not restore baseline label")

    result = {"ok": not FAILS, "test": "micro_edit", "failures": FAILS, "notes": NOTES, "temp_dir": str(work)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
