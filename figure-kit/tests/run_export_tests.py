# -*- coding: utf-8 -*-
"""Rendering, hard-check, visual-helper and source-protection tests.

Requires draw.io Desktop CLI, Pillow and pypdf. Run via:
    uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python figure-kit/tests/run_export_tests.py
"""
from __future__ import annotations

import os as _os
import sys as _sys

_os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
_sys.dont_write_bytecode = True

import json
import sys
import tempfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
KIT_ROOT = TESTS_DIR.parent
sys.path.insert(0, str(KIT_ROOT))

from figure_kit import DrawioBuilder, FigureProject, SourceModifiedError  # noqa: E402
from figure_kit.builder import sha256_file  # noqa: E402
from figure_kit.checks import DrawioDoc, run_checks, summarize_report  # noqa: E402
from figure_kit.export import doctor, export_diagram, layout_drawio, normalize_drawio  # noqa: E402
from figure_kit.visual import crop_regions, overlay_grid, side_by_side  # noqa: E402

FAILS: list[str] = []
NOTES: dict = {}


def check(cond: bool, msg: str) -> None:
    if not cond:
        FAILS.append(msg)


def _svg_asset(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="240" height="120" viewBox="0 0 240 120">'
        '<rect x="4" y="4" width="232" height="112" rx="14" fill="#E7EEF5" stroke="#17324D" stroke-width="4"/>'
        '<circle cx="62" cy="60" r="26" fill="#A45A00"/>'
        '<rect x="112" y="34" width="96" height="16" rx="6" fill="#17324D"/>'
        '<rect x="112" y="62" width="68" height="12" rx="5" fill="#222B33"/>'
        '</svg>\n', encoding="utf-8")


def _png_asset(path: Path, w: int = 400, h: int = 200) -> None:
    from PIL import Image, ImageDraw
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (w, h), "#EAF0F4")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([12, 12, w - 12, h - 12], radius=18, outline="#17324D", width=6, fill="#F8FAFC")
    d.rectangle([40, 50, 170, 150], fill="#17324D")
    d.rectangle([210, 60, w - 40, 100], fill="#A45A00")
    d.rectangle([210, 115, w - 70, 145], fill="#222B33")
    im.save(path, format="PNG")


def main() -> int:
    info = doctor()
    NOTES["doctor_status"] = info["status"]
    NOTES["dependencies"] = {k: v["present"] for k, v in info["dependencies"].items()}
    if info["status"] != "ok":
        FAILS.append("draw.io Desktop CLI is required for full export tests")
    for mod in ("PIL", "pypdf"):
        if not info["dependencies"].get(mod, {}).get("present"):
            FAILS.append(f"required optional package missing: {mod}")
    if FAILS:
        print(json.dumps({"ok": False, "test": "export", "failures": FAILS, "notes": NOTES}, ensure_ascii=False, indent=2))
        return 1

    work = Path(tempfile.mkdtemp(prefix="figure-kit-export-"))
    project = work / "demo"
    (project / "assets").mkdir(parents=True)
    (project / "src").mkdir()
    build_script = project / "src" / "build.py"
    build_script.write_text("# synthetic export acceptance build placeholder\n", encoding="utf-8")
    svg = project / "assets" / "icon.svg"
    png = project / "assets" / "panel.png"
    _svg_asset(svg)
    _png_asset(png)

    b = DrawioBuilder(640, 360, diagram_id="demo", diagram_name="Synthetic demo")
    b.text(40, 24, 560, 32, "Synthetic acceptance figure", fs=20, bold=True, id="title_main")
    b.rect(60, 96, 160, 70, fill="#EEF3F8", stroke="#17324D", sw=1.2, rounded=True, arc=12,
           value="Source data", fs=12, id="card_source")
    b.rect(420, 96, 160, 70, fill="#EEF3F8", stroke="#17324D", sw=1.2, rounded=True, arc=12,
           value="Final output", fs=12, id="card_output")
    b.edge([(220, 131), (420, 131)], end="block", sw=1.4, id="edge_main")
    b.image(60, 220, 120, 60, svg, fit="contain", name="icon.svg",
            source="synthetic vector authored by tests", status="illustrative", id="img_icon")
    b.image(400, 210, 160, 80, png, fit="cover", name="panel.png",
            source="synthetic raster authored by tests", status="illustrative", id="img_panel")

    drawio = project / "figure.drawio"
    proj = FigureProject(project)
    proj.prepare_build(drawio)
    template = {
        "page_size": [640, 360], "export_scale": 2, "expected_formats": ["png", "svg", "pdf"],
        "expected_image_cells": 2, "expected_assets": 2,
    }
    manifest = proj.commit_build(
        b, drawio, figure_id="demo", title="Synthetic acceptance figure", mode="new",
        venue="tests", data={"source": "illustrative", "files": []}, formulas=[],
        template=template, build_script=build_script,
        purpose="Synthetic export acceptance test.",
    )
    check(manifest["checksums"]["drawio"] == sha256_file(drawio), "manifest drawio checksum mismatch")

    res = export_diagram(drawio, project / "exports", basename="demo", formats=["png", "svg", "pdf"],
                         scale=2, embed=True, embed_svg_fonts=True)
    proj.record_exports(res)
    report = run_checks(project, proj.manifest, export_files=res["files"], run_reexport=True)
    proj.record_checks(report)
    NOTES["summary"] = summarize_report(report).splitlines()[0]
    NOTES["hard_failures"] = report.get("hard_failures", 0)
    check(report["overall"] == "pass" and report.get("hard_failures", 0) == 0,
          f"full export check failed: {report.get('hard_failures')} hard failure(s)")
    items = {i["id"]: i for i in report.get("items", [])}
    required_pass = (
        "xml_parse", "single_page", "ids_unique", "refs_valid", "edge_geometry",
        "page_size_matches_template", "no_out_of_bounds", "edges_within_page",
        "no_external_images", "embedded_images_valid", "image_cells_count", "embedded_assets_count",
        "asset_min_resolution", "editable_structure", "export_png_dimensions",
        "export_svg_dimensions", "export_svg_no_external_refs", "export_pdf_page",
        "embedded_diagram_png", "embedded_diagram_png_svg",
    )
    for key in required_pass:
        check(items.get(key, {}).get("status") == "pass", f"expected check pass: {key} -> {items.get(key, {}).get('status')}")
    for key in ("export_png_parse", "export_svg_parse", "export_pdf_parse", "reexport_png_identical",
                "reexport_svg_equivalent"):
        if key in items:
            check(items[key].get("status") == "pass", f"expected check pass: {key} -> {items[key].get('status')}")

    from PIL import Image
    png_path = Path(res["files"]["png"])
    with Image.open(png_path) as im:
        size = im.size
    NOTES["png_size"] = list(size)
    check(size == (1282, 722), f"PNG size {size} != (1282, 722)")

    svg_text = Path(res["files"]["svg"]).read_text(encoding="utf-8")
    check('viewBox="0 0 640 360"' in svg_text, "SVG viewBox mismatch")

    pdf_path = Path(res["files"]["pdf"])
    check(pdf_path.stat().st_size > 1000, "PDF export unexpectedly small")
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(pdf_path))
        check(len(reader.pages) == 1, f"PDF page count {len(reader.pages)} != 1")
    except Exception as exc:
        FAILS.append(f"PDF verification failed: {type(exc).__name__}: {exc}")

    boxes = [
        {"id": "top", "bbox": [40, 20, 560, 80]},
        {"id": "middle", "bbox": [50, 90, 540, 90]},
        {"id": "bottom", "bbox": [50, 200, 540, 100]},
    ]
    crops = crop_regions(png_path, boxes, project / "_qa" / "crops", scale=2.0)
    check(len(crops) == 3 and all(Path(c["path"]).is_file() for c in crops), "visual crops missing")
    compare = side_by_side(project / "assets" / "panel.png", png_path, project / "_qa" / "compare.png",
                           labels=("Synthetic asset", "Export"), target_height=360)
    check(Path(compare["path"]).is_file(), "side-by-side comparison missing")
    grid = overlay_grid(png_path, project / "_qa" / "grid.png", step=50, scale=2.0)
    check(Path(grid["path"]).is_file(), "grid overlay missing")
    NOTES["qa_files"] = [compare["path"], grid["path"], crops[0]["path"]]

    norm = normalize_drawio(drawio, project / "_qa" / "normalized.drawio")
    check(Path(norm["output"]).is_file() and DrawioDoc(Path(norm["output"])).diagram_count == 1,
          "normalize_drawio output invalid")
    small = DrawioBuilder(320, 200, diagram_id="lay", diagram_name="Lay")
    a = small.rect(20, 20, 80, 40, fill="#EEEEEE", value="A", id="node_a")
    c = small.rect(200, 120, 80, 40, fill="#EEEEEE", value="B", id="node_b")
    small.edge([(100, 40), (200, 140)], end="block", source=a, target=c, id="edge_ab")
    src_lay = small.save(project / "_qa" / "layout_in.drawio")
    lay = layout_drawio(src_lay, project / "_qa" / "layout_out.drawio", layout="verticalFlow")
    check(Path(lay["output"]).is_file() and DrawioDoc(Path(lay["output"])).diagram_count == 1,
          "layout_drawio output invalid")

    # Source protection: append tamper comment; rebuild must refuse and snapshot on force.
    with open(drawio, "a", encoding="utf-8") as fh:
        fh.write("\n<!-- synthetic manual edit for protection test -->\n")
    tampered = sha256_file(drawio)
    refused = False
    try:
        proj.prepare_build(drawio, force=False)
    except SourceModifiedError:
        refused = True
    check(refused, "tampered drawio rebuild was not refused")
    check(sha256_file(drawio) == tampered, "tampered drawio changed without force")
    prep = proj.prepare_build(drawio, force=True)
    check(prep["backup"] is not None and Path(prep["backup"]).is_dir(), "force rebuild did not snapshot")
    backups = proj.backups()
    check(any((b / "files" / "figure.drawio").is_file() and
              sha256_file(b / "files" / "figure.drawio") == tampered for b in backups),
          "tampered copy not preserved in backup")

    result = {"ok": not FAILS, "test": "export", "failures": FAILS, "notes": NOTES, "temp_dir": str(project)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
