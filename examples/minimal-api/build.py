# -*- coding: utf-8 -*-
"""Minimal figure-kit example: build, export and check one synthetic figure.

Recommended (from the repository root, builds in a scratch directory):

    python scripts/build_examples.py --only minimal-api

Or copy this folder to a scratch directory and run it with the repository
``figure-kit`` folder on ``PYTHONPATH``.
"""
from __future__ import annotations

import sys
from pathlib import Path

from figure_kit import DrawioBuilder, FigureProject, SourceModifiedError
from figure_kit.checks import run_checks, summarize_report
from figure_kit.export import export_diagram

ROOT = Path(__file__).resolve().parent


def pick_font() -> str:
    """Return an installed sans-serif family so the font check never falls back silently."""
    try:
        import tkinter
        import tkinter.font as tkfont

        root = tkinter.Tk()
        root.withdraw()
        names = list(tkfont.families(root))
        root.destroy()
    except Exception:
        return "Arial"
    for preferred in ("Arial", "Helvetica", "Liberation Sans", "DejaVu Sans", "Segoe UI", "Calibri"):
        if preferred in names:
            return preferred
    return "Arial"


def main() -> int:
    font = pick_font()
    drawio = ROOT / "figure.drawio"
    proj = FigureProject(ROOT)
    try:
        proj.prepare_build(drawio, force="--force" in sys.argv[1:])
    except SourceModifiedError as exc:
        print(f"BUILD REFUSED: {exc}")
        return 3

    b = DrawioBuilder(640, 360, diagram_id="minimal-example", diagram_name="Minimal figure-kit example",
                      font_family=font, background="#FFFFFF")
    b.text(36, 26, 568, 28, "Minimal figure-kit example", fs=16, bold=True, color="#1F2A37",
           align="left", id="title")
    b.text(36, 55, 568, 14, "Synthetic demo — native cards, one embedded SVG icon, editable .drawio source.",
           fs=8.5, italic=True, color="#52606D", align="left", id="subtitle")
    b.image(300, 92, 40, 40, ROOT / "assets" / "icon_pipeline.svg", fit="contain",
            name="icon_pipeline.svg", source="original SVG icon authored for this example",
            status="illustrative", mockup=True, id="icon_pipeline")

    cards = [
        ("card_input", "1", "Collect inputs", "Source files and brief", 40),
        ("card_build", "2", "Build figure", "Native drawio objects", 232),
        ("card_check", "3", "Check & export", "PNG, SVG, PDF and manifest", 424),
    ]
    for cid, badge, label, detail, x in cards:
        b.rect(x, 150, 176, 88, fill="#F5F8FC", stroke="#17324D", sw=1.2, rounded=True, arc=12, id=cid)
        b.ellipse(x + 12, 164, 22, 22, fill="#17324D", stroke="none", sw=0, value=badge, fs=10,
                  bold=True, color="#FFFFFF", id=f"badge_{cid}")
        b.text(x + 42, 162, 122, 24, label, fs=10.5, bold=True, color="#1F2A37", align="left",
               id=f"label_{cid}")
        b.text(x + 12, 198, 152, 24, detail, fs=8.2, color="#52606D", align="left", id=f"detail_{cid}")

    b.edge([(218, 194), (228, 194)], color="#222B33", sw=1.2, end="block", end_size=4, id="arrow_1")
    b.edge([(410, 194), (420, 194)], color="#222B33", sw=1.2, end="block", end_size=4, id="arrow_2")
    b.text(36, 286, 568, 16, "editable .drawio  ·  figure_manifest.json  ·  PNG / SVG / PDF exports",
           fs=8, color="#52606D", align="center", id="footer")

    template = {
        "page_size": [640, 360],
        "export_scale": 2,
        "expected_formats": ["png", "svg", "pdf"],
        "expected_image_cells": b.embedded_image_count,
        "expected_assets": len(b.asset_records()),
        "fonts": [font],
    }
    proj.commit_build(
        b, drawio, figure_id="minimal-api", title="Minimal figure-kit example", mode="new",
        venue="pending_venue", data={"source": "none", "files": []}, formulas=[], template=template,
        build_script=Path(__file__),
        purpose="Synthetic minimal example: three native cards, one embedded SVG icon, manifest and exports.",
    )
    res = export_diagram(drawio, ROOT / "exports", basename="figure", formats=["png", "svg", "pdf"],
                         scale=2, embed=True, embed_svg_fonts=True)
    proj.record_exports(res)
    report = run_checks(ROOT, proj.manifest, export_files=res["files"], run_reexport=True)
    proj.record_checks(report)
    proj.write_readme(
        purpose="Synthetic minimal example showing the figure-kit builder, manifest, exports and hard checks.",
        boundary=["Synthetic illustrative example authored for the paper-figures repository; "
                  "not a real publication figure."],
        citation="Original synthetic example; no third-party figures, data or fonts are included.",
        acceptance_commands=["python scripts/build_examples.py --only minimal-api"],
        build_command="python build.py  (inside a scratch copy, with PYTHONPATH=<repo>/figure-kit)",
    )
    print(summarize_report(report))
    print(f"WROTE {drawio}")
    return 0 if report["overall"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
