# -*- coding: utf-8 -*-
"""Synthetic paper-style framework figure built with figure-kit.

Demonstrates: native shapes/text/edges, rotated side labels (vtext), self-authored
SVG icon assets, a matplotlib-rendered formula asset, data-driven mini chart and
matrix from JSON files, label overrides, manifest + hard QA + re-export checks.

All labels, values, formulas and artwork are synthetic illustrative content
authored for this example; none come from a real paper or dataset.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from figure_kit import DrawioBuilder, FigureProject, SourceModifiedError
from figure_kit.checks import run_checks, summarize_report
from figure_kit.export import export_diagram

ROOT = Path(__file__).resolve().parents[1]


def pick_font() -> str:
    """Pick an installed serif family (fallback to sans) to keep the font check hard-passing."""
    try:
        import tkinter
        import tkinter.font as tkfont

        root = tkinter.Tk()
        root.withdraw()
        names = list(tkfont.families(root))
        root.destroy()
    except Exception:
        return "Arial"
    for preferred in ("Times New Roman", "Liberation Serif", "DejaVu Serif", "Georgia",
                      "Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"):
        if preferred in names:
            return preferred
    return "Arial"


def load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def render_formula(src: str, dest: Path, width: float, height: float, fontsize: float) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["svg.hashsalt"] = "paper-figures-synthetic-formula"
    fig = plt.figure(figsize=(width / 72.0, height / 72.0), dpi=72)
    fig.patch.set_alpha(0.0)
    fig.text(0.5, 0.5, f"${src}$", ha="center", va="center", fontsize=fontsize, color="#1F2A37")
    dest.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(dest, format="svg", transparent=True, metadata={"Date": None})
    plt.close(fig)


def draw_card(b: DrawioBuilder, x: float, y: float, w: float, h: float, *, fill: str, stroke: str,
              title: str, detail: str, icon: str | None = None, icon_name: str = "", cid: str = "") -> None:
    b.rect(x, y, w, h, fill=fill, stroke=stroke, sw=1.1, rounded=True, arc=10, id=f"card_{cid}")
    if icon:
        b.image(x + 10, y + (h - 36) / 2.0, 36, 36, ROOT / "assets" / icon, fit="contain", name=icon_name,
                source="original SVG icon authored for this example", status="illustrative", mockup=True,
                id=f"icon_{cid}")
        tx = x + 54
    else:
        tx = x + 14
    tw = x + w - tx - 12
    b.text(tx, y + 12, tw, 18, title, fs=10.2, bold=True, color="#1F2A37", align="left",
           id=f"label_{cid}")
    b.text(tx, y + 33, tw, 32, detail, fs=8.0, color="#52606D", align="left", valign="top",
           id=f"detail_{cid}")


def main() -> int:
    font = pick_font()
    labels = load("src/labels.json")
    formulas = load("src/formulas.json")
    bars = load("data/bars.json")
    matrix = load("data/matrix.json")
    L = lambda raw: labels.get(raw, raw)

    for f in formulas:
        render_formula(f["source"], ROOT / "assets" / f"formula_{f['id']}.svg",
                       float(f.get("width", 300)), float(f.get("height", 46)), float(f.get("fontsize", 14)))

    drawio = ROOT / "figure.drawio"
    proj = FigureProject(ROOT)
    try:
        proj.prepare_build(drawio, force="--force" in sys.argv[1:])
    except SourceModifiedError as exc:
        print(f"BUILD REFUSED: {exc}")
        return 3

    INK, MUTED = "#1F2A37", "#52606D"
    PRIMARY, AMBER, TEAL = "#1F4E79", "#B45309", "#0F766E"
    PANEL_BORDER = "#C9D3DF"

    b = DrawioBuilder(860, 620, diagram_id="field-lab-framework",
                      diagram_name="Synthetic field-to-lab monitoring framework",
                      font_family=font, background="#FFFFFF")

    # ---- header
    b.text(36, 18, 788, 28, "A synthetic field-to-lab monitoring framework", fs=17, bold=True,
           color=INK, align="left", id="title")
    b.text(36, 46, 788, 14,
           "Illustrative example authored for paper-figures — all labels, values and formulas are synthetic.",
           fs=8.5, italic=True, color=MUTED, align="left", id="subtitle")
    b.edge([(36, 64), (824, 64)], color=PANEL_BORDER, sw=0.9, id="header_rule")

    # ---- band backgrounds + rotated side labels (vtext)
    bands = [
        ("band_collect", 76, 138, "#F4F7FB", PRIMARY, "Data collection", 145, 118),
        ("band_model", 232, 166, "#FBF6EE", AMBER, "Model & scoring", 315, 140),
        ("band_review", 416, 168, "#EEF6F4", TEAL, "Review & reporting", 500, 140),
    ]
    for bid, y, h, fill, accent, label, cy, length in bands:
        b.rect(36, y, 30, h, fill=accent, stroke="none", sw=0, rounded=True, arc=14, id=f"strip_{bid}")
        b.vtext(51, cy, length, 20, label, fs=9.5, bold=True, color="#FFFFFF", id=f"vlabel_{bid}")
        b.rect(70, y, 754, h, fill=fill, stroke=PANEL_BORDER, sw=0.9, rounded=True, arc=12,
               id=f"panel_{bid}")

    # ---- stage connectors between bands
    b.edge([(184, 214), (184, 232)], color=INK, sw=1.4, end="block", end_size=4, id="stage_1_to_2")
    b.edge([(184, 398), (184, 416)], color=INK, sw=1.4, end="block", end_size=4, id="stage_2_to_3")

    # ---- band 1: data collection
    cards1 = [
        ("sensors", "Field sensors", "Soil moisture, rainfall & temperature", "sensor_icon.svg"),
        ("gateway", "Edge gateway", "Timestamps and quality flags each record", "gateway_icon.svg"),
        ("records", "Validated records", "Illustrative panel of 120 monitoring days", "records_icon.svg"),
    ]
    for i, (cid, title, detail, icon) in enumerate(cards1):
        x = 86 + i * 246
        draw_card(b, x, 110, 230, 82, fill="#FFFFFF", stroke=PRIMARY, title=title, detail=detail,
                  icon=icon, icon_name=icon, cid=cid)
        if i < 2:
            b.edge([(x + 232, 151), (x + 244, 151)], color=INK, sw=1.2, end="block", end_size=4,
                   id=f"flow_{cid}")

    # ---- band 2: model and scoring
    draw_card(b, 86, 252, 196, 68, fill="#FFFFFF", stroke=PRIMARY, title="Feature window",
              detail="Rolling 14-day summary of records", icon="records_icon.svg",
              icon_name="records_icon.svg", cid="window")
    b.edge([(284, 286), (304, 286)], color=INK, sw=1.2, end="block", end_size=4, id="flow_window")
    draw_card(b, 306, 252, 196, 68, fill="#FFFFFF", stroke=AMBER, title=L("Scoring model"),
              detail="Maps a window to a synthetic score", icon="model_icon.svg",
              icon_name="model_icon.svg", cid="model")

    f = formulas[0]
    b.text(86, 324, 300, 14, "Illustrative scoring equation (synthetic)", fs=8.0, italic=True,
           color=MUTED, align="left", id="formula_caption")
    b.image(86, 342, 300, 38, ROOT / "assets" / f"formula_{f['id']}.svg", fit="contain",
            name=f"formula_{f['id']}.svg", source=f"formula_{f['id']}.json (synthetic illustrative formula)",
            status=f["status"], mockup=False, id=f"formula_{f['id']}")

    # illustrative mini bar chart panel (native shapes from data/bars.json)
    px, py, pw, ph = (float(bars["panel"][k]) for k in ("x", "y", "w", "h"))
    b.rect(px, py, pw, ph, fill="#FFFFFF", stroke=PANEL_BORDER, sw=0.9, rounded=True, arc=10,
           id="panel_bars")
    b.text(px + 12, py + 8, pw - 24, 16, bars["title"], fs=9.2, bold=True, color=INK, align="left",
           id="bars_title")
    b.edge([(502, 286), (538, 286)], color=INK, sw=1.2, end="block", end_size=4, id="flow_model_to_bars")
    plot = bars["plot"]
    bar_x = float(plot["bar_x"])
    vals = [float(v) for v in bars["values"]]
    vmax = float(bars.get("max_value", max(vals) or 1.0))
    row_h = float(plot["row_h"])
    gap = float(plot["gap"])
    top = float(plot["top"])
    b.edge([(bar_x, top - 4), (bar_x, top + len(vals) * (row_h + gap) - gap + 3)],
           color=PANEL_BORDER, sw=0.9, id="bars_baseline")
    for i, (lab, v) in enumerate(zip(bars["labels"], vals)):
        ry = top + i * (row_h + gap)
        b.text(float(plot["label_x"]), ry - 1, 34, 14, str(lab), fs=7.5, color=MUTED, align="left",
               id=f"bar_label_{i + 1}")
        width = max(2.0, float(plot["max_width"]) * v / vmax)
        b.rect(bar_x, ry, width, row_h, fill=PRIMARY, stroke="none", sw=0, rounded=False,
               id=f"bar_{i + 1}")
        b.text(bar_x + width + 4, ry - 1, 36, 14, f"{v:.2f}", fs=7.2, color=MUTED, align="left",
               id=f"bar_value_{i + 1}")

    # ---- band 3: review and reporting
    mx, my, mw, mh = (float(matrix["panel"][k]) for k in ("x", "y", "w", "h"))
    b.rect(mx, my, mw, mh, fill="#FFFFFF", stroke=PANEL_BORDER, sw=0.9, rounded=True, arc=10,
           id="panel_matrix")
    b.text(mx + 10, my + 6, mw - 20, 16, matrix["title"], fs=9.2, bold=True, color=INK, align="left",
           id="matrix_title")
    grid = matrix["grid"]
    gx0, gy0 = float(grid["grid_x"]), float(grid["grid_y"])
    cell, cgap = float(grid["cell"]), float(grid["gap"])
    palette = matrix["palette"]
    for c, col in enumerate(matrix["cols"]):
        cx = gx0 + c * (cell + cgap)
        b.text(cx, gy0 - 16, cell, 12, str(col), fs=7.5, color=MUTED, align="center",
               id=f"matrix_col_{c + 1}")
    for r, row in enumerate(matrix["values"]):
        ry = gy0 + r * (cell + cgap)
        b.text(float(grid["label_x"]) + 2, ry, 14, cell, str(matrix["rows"][r]), fs=7.5, color=MUTED,
               align="right", id=f"matrix_row_{r + 1}")
        for c, val in enumerate(row):
            cx = gx0 + c * (cell + cgap)
            b.rect(cx, ry, cell, cell, fill=palette[int(val)], stroke="#FFFFFF", sw=0.8,
                   rounded=False, id=f"matrix_r{r + 1}_c{c + 1}")

    b.edge([(284, 502), (302, 502)], color=INK, sw=1.2, end="block", end_size=4, id="flow_matrix")
    b.rect(304, 462, 180, 80, fill="#FFFFFF", stroke=PRIMARY, sw=1.1, rounded=True, arc=10,
           id="card_threshold")
    b.text(320, 474, 148, 20, "Review threshold", fs=10.2, bold=True, color=INK, align="left",
           id="label_threshold")
    b.text(320, 498, 148, 30, "Scores above the cut-off are flagged", fs=8.0, color=MUTED,
           align="left", valign="top", id="detail_threshold")
    b.edge([(484, 502), (504, 502)], color=INK, sw=1.2, end="block", end_size=4, id="flow_threshold")
    draw_card(b, 506, 448, 302, 108, fill="#FFFFFF", stroke=AMBER, title="Sign-off & reporting",
              detail="Flagged cases are reviewed by an owner before the monthly summary is released.",
              icon="review_icon.svg", icon_name="review_icon.svg", cid="signoff")

    # ---- build, export, check, README
    template = {
        "page_size": [860, 620],
        "export_scale": 2,
        "expected_formats": ["png", "svg", "pdf"],
        "expected_image_cells": b.embedded_image_count,
        "expected_assets": len(b.asset_records()),
        "fonts": [font],
    }
    proj.commit_build(
        b, drawio, figure_id="paper-framework", title="Synthetic field-to-lab monitoring framework",
        mode="new", venue="pending_venue",
        data={"source": "illustrative", "files": ["data/bars.json", "data/matrix.json"],
              "transform": [
                  f"bar width = value / {vmax:g} * {plot['max_width']} (illustrative values: {vals})",
                  "matrix cell fill = palette[value] from a synthetic 4x4 state grid",
              ]},
        formulas=[{"id": f["id"], "source": f["source"], "status": f["status"], "note": f.get("note", "")}
                  for f in formulas],
        template=template, build_script=Path(__file__),
        purpose="Synthetic paper-style framework example for figure-redraw (mode: new).",
    )
    res = export_diagram(drawio, ROOT / "exports", basename="figure", formats=["png", "svg", "pdf"],
                         scale=2, embed=True, embed_svg_fonts=True)
    proj.record_exports(res)
    report = run_checks(ROOT, proj.manifest, export_files=res["files"], run_reexport=True)
    proj.record_checks(report)
    proj.write_readme(
        purpose="Synthetic paper-style framework figure built through figure-kit with native objects, "
                "self-authored SVG icons, a formula asset and illustrative data-driven mini visuals.",
        boundary=[
            "Synthetic illustrative example authored for the paper-figures repository; not a real "
            "publication figure, dataset or study.",
            "All labels, values, formulas and SVG icons are original and synthetic; statuses mark them "
            "illustrative / needs_review.",
            "Not for reuse as scientific evidence without replacing the illustrative content.",
        ],
        citation="Original synthetic example; no third-party figures, data, photos or fonts are included.",
        acceptance_commands=["python scripts/build_examples.py --only paper-framework"],
        build_command="python src/build.py  (inside a scratch copy, with PYTHONPATH=<repo>/figure-kit)",
        overrides=[
            {"kind": "label", "target": "Scoring model", "value": L("Scoring model"), "note": "src/labels.json"},
            {"kind": "formula", "target": f["id"], "value": f["source"], "note": "src/formulas.json (needs_review)"},
        ],
    )
    print(summarize_report(report))
    print(f"WROTE {drawio}")
    return 0 if report["overall"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
