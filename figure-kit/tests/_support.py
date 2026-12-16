# -*- coding: utf-8 -*-
"""Shared synthetic fixtures for the public figure-kit test suite.

Everything created here is authored by this repository's tests. No external
figures, datasets, fonts, icons or text are copied.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


PALETTE: dict[str, str] = {
    "background": "#FAF8F3",
    "primary_accent": "#17324D",
    "secondary_accent": "#A45A00",
    "neutral": "#222B33",
    "warning": "#8F2D3F",
}


def pick_font() -> str:
    """Return an installed font family when tkinter probing is available."""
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
    for name in names:
        if name and not name.startswith("@"):
            return name
    return "Arial"


def style_tokens(font_family: str | None = None) -> dict[str, Any]:
    font = font_family or pick_font()
    return {
        "schema_version": "1.0",
        "name": "Synthetic pipeline style",
        "color_roles": dict(PALETTE),
        "palette": [
            {"name": "Paper", "hex": PALETTE["background"], "role": "background"},
            {"name": "Deep blue", "hex": PALETTE["primary_accent"], "role": "primary_accent"},
            {"name": "Amber", "hex": PALETTE["secondary_accent"], "role": "secondary_accent"},
            {"name": "Ink", "hex": PALETTE["neutral"], "role": "neutral"},
            {"name": "Brick", "hex": PALETTE["warning"], "role": "warning"},
        ],
        "fonts": {
            "family": font,
            "fallbacks": ["Helvetica", "DejaVu Sans"],
            "sizes": {"title": 24, "heading": 16, "body": 13, "label": 12, "caption": 10.5},
            "weights": {"title": "bold", "heading": "bold", "body": "normal", "label": "bold", "caption": "normal"},
        },
        "lines": {"width": 1.2, "thin": 0.8, "heavy": 1.8, "dash": "4 3"},
        "shapes": {"corner_radius": 10, "rounded": True, "stroke_width": 1.2},
        "arrows": {"style": "block", "size": 6, "dashed": False},
        "spacing": {"grid": 8, "padding": 14, "gap": 16, "safe_margin": 24},
        "texture": {"style": "flat", "gradient": False, "shadow": False},
        "accessibility": {
            "text_roles": ["neutral"],
            "graphical_roles": ["primary_accent", "secondary_accent"],
            "text_contrast_min": 4.5,
            "graphic_contrast_min": 3.0,
            "grayscale_delta_l_min": 15,
            "extra_pairs": [
                {"fg_role": "warning", "bg_role": "background", "kind": "graphical"},
            ],
        },
        "source_refs": [
            {
                "id": "A",
                "ref": "reference/A_palette.svg (synthetic illustrative anchor)",
                "lends": ["color_roles", "palette", "flat texture"],
                "does_not_lend": ["layout", "icons", "text", "marks"],
                "use": "palette and color roles only",
            }
        ],
        "do_not_borrow": ["photos", "shadows", "gradients", "third-party icons"],
    }


def layout_skeleton(font_family: str | None = None) -> dict[str, Any]:
    del font_family
    return {
        "schema_version": "1.0",
        "name": "Two-stage horizontal flow",
        "canvas": {"width": 960, "height": 540, "unit": "px", "venue": "report/PPT (16:9)", "background": PALETTE["background"]},
        "panels": [
            {"id": "panel_header", "bbox": [40, 24, 880, 64], "role": "title", "reading_order": 1, "capacity": 1, "resizable": False},
            {"id": "panel_left", "bbox": [40, 110, 420, 382], "role": "stage", "title": "1 · Inputs", "reading_order": 2, "capacity": 2},
            {"id": "panel_right", "bbox": [500, 110, 420, 382], "role": "stage", "title": "2 · Build and check", "reading_order": 3, "capacity": 3},
        ],
        "slots": [
            {"id": "slot_title", "panel_id": "panel_header", "type": "text", "bbox": [56, 34, 848, 44], "max_items": 1, "max_chars": 120, "required": True},
            {"id": "slot_input", "panel_id": "panel_left", "type": "node", "bbox": [70, 180, 360, 100], "max_items": 1, "max_chars": 80, "aspect": 3.6, "required": True},
            {"id": "slot_build", "panel_id": "panel_right", "type": "node", "bbox": [530, 160, 360, 100], "max_items": 1, "max_chars": 80, "aspect": 3.6, "required": True},
            {"id": "slot_check", "panel_id": "panel_right", "type": "node", "bbox": [530, 320, 360, 100], "max_items": 1, "max_chars": 80, "aspect": 3.6, "required": True},
        ],
        "flow": [
            {"id": "f1", "from": "slot_input", "to": "slot_build", "kind": "arrow"},
            {"id": "f2", "from": "slot_build", "to": "slot_check", "kind": "arrow"},
        ],
        "constraints": {"canvas_size": [960, 540], "margin": 24, "grid": 8, "min_font_pt": 10},
        "source_refs": [
            {
                "ref": "reference/B_layout.svg (synthetic illustrative anchor)",
                "lends": ["two-stage left-to-right flow", "reading order"],
                "does_not_lend": ["colors", "typography", "text"],
                "use": "layout skeleton only",
            }
        ],
    }


def content_fixture() -> dict[str, Any]:
    modules = [
        {"id": "m_title", "label": "Synthetic pipeline demo", "detail": "Authored for tests; no real data.", "slot_id": "slot_title", "status": "illustrative", "semantic_role": "neutral"},
        {"id": "m_input", "label": "Collect inputs", "detail": "Reviewed source files", "slot_id": "slot_input", "badge": "1", "status": "illustrative", "semantic_role": "primary_accent"},
        {"id": "m_build", "label": "Build figure", "detail": "Native drawio objects", "slot_id": "slot_build", "badge": "2", "status": "illustrative", "semantic_role": "secondary_accent"},
        {"id": "m_check", "label": "Check output", "detail": "Structure and exports", "slot_id": "slot_check", "badge": "3", "status": "illustrative", "semantic_role": "warning"},
    ]
    labels = []
    for m in modules:
        labels.append(m["label"])
        labels.append(m["detail"])
    return {
        "schema_version": "1.0",
        "story": "Inputs are collected, turned into an editable figure, and checked before delivery.",
        "modules": modules,
        "edges": [
            {"id": "e1", "from": "m_input", "to": "m_build", "kind": "arrow"},
            {"id": "e2", "from": "m_build", "to": "m_check", "kind": "arrow"},
        ],
        "labels_exact": labels,
        "annotations": [],
        "data_slots": [],
        "claims": [
            {"id": "c1", "text": "A figure is built and checked before delivery.", "source": "synthetic test fixture"},
        ],
        "confirmed_by_user": True,
    }


def brief_markdown() -> str:
    return """# Compose brief — synthetic-demo

## 1. Story / claim
Inputs are collected, turned into an editable figure, and checked before delivery.

## 2. Output scene
- Primary: report figure on a 960 x 540 px canvas, exported as PNG 2x, SVG and PDF.
- Venue: pending_venue; this is a synthetic test fixture.
- Language: English labels.

## 3. Must-have content + sources
- All labels come from `contracts/content.json`.
- Claims: a figure is built and checked before delivery (synthetic test fixture).
- No data chart, no real dataset and no third-party artwork are used.

## 4. Reference roles
| Ref | Anchor | Borrow | Do NOT borrow | Use |
|---|---|---|---|---|
| A | `reference/A_palette.svg` (synthetic) | palette and semantic color roles | layout, text, marks | style_tokens.json |
| B | `reference/B_layout.svg` (synthetic) | two-stage left-to-right flow | colors, typography, text | layout_skeleton.json |
| C | `reference/C_symbols.svg` (synthetic) | numbered badges and block arrows | brand marks, icon art | variants |

All anchors are synthetic vector specimens authored for this test fixture.

## 5. Hard constraints
- Canvas 960 x 540 px, 16:9, safe margin 24 px.
- Body/label sizes at least 10 px; text contrast >= 4.5:1; graphical contrast >= 3:1.
- Every exact label in `content.json` must appear verbatim.
- Editable `.drawio` plus PNG, SVG and PDF exports.

## 6. Out of scope / non-goals
- No data charts, photographs, external icons or generated imagery.
- This synthetic fixture is not a real publication figure.

## 7. Gate log
- Automated test fixture: confirmations are simulated by the test harness.
"""


ANCHOR_A = """<svg xmlns="http://www.w3.org/2000/svg" width="400" height="160" viewBox="0 0 400 160">
  <rect width="400" height="160" fill="#FFFFFF"/>
  <text x="20" y="30" font-family="Arial" font-size="16" font-weight="bold" fill="#17324D">Synthetic palette anchor A</text>
  <rect x="20" y="50" width="60" height="50" rx="6" fill="#FAF8F3" stroke="#222B33"/>
  <rect x="96" y="50" width="60" height="50" rx="6" fill="#17324D"/>
  <rect x="172" y="50" width="60" height="50" rx="6" fill="#A45A00"/>
  <rect x="248" y="50" width="60" height="50" rx="6" fill="#8F2D3F"/>
  <text x="20" y="136" font-family="Arial" font-size="11" fill="#222B33">Flat fills; synthetic specimen for tests.</text>
</svg>
"""

ANCHOR_B = """<svg xmlns="http://www.w3.org/2000/svg" width="520" height="280" viewBox="0 0 520 280">
  <rect width="520" height="280" fill="#FFFFFF"/>
  <text x="20" y="28" font-family="Arial" font-size="16" font-weight="bold" fill="#333333">Synthetic layout anchor B</text>
  <rect x="20" y="46" width="480" height="40" rx="5" fill="#F0F0F0" stroke="#666666"/>
  <rect x="20" y="104" width="200" height="150" rx="5" fill="#EEEEEE" stroke="#666666" stroke-dasharray="5 4"/>
  <rect x="300" y="104" width="200" height="150" rx="5" fill="#EEEEEE" stroke="#666666" stroke-dasharray="5 4"/>
  <path d="M220 180 H300" stroke="#444444" stroke-width="2" fill="none"/>
  <path d="M296 172 L308 180 L296 188 Z" fill="#444444"/>
  <text x="20" y="272" font-family="Arial" font-size="11" fill="#555555">Synthetic graybox specimen; not derived from a published figure.</text>
</svg>
"""

ANCHOR_C = """<svg xmlns="http://www.w3.org/2000/svg" width="420" height="160" viewBox="0 0 420 160">
  <rect width="420" height="160" fill="#FFFFFF"/>
  <text x="20" y="28" font-family="Arial" font-size="16" font-weight="bold" fill="#17324D">Synthetic symbol anchor C</text>
  <rect x="20" y="54" width="160" height="48" rx="10" fill="#FAF8F3" stroke="#222B33" stroke-width="1.5"/>
  <circle cx="48" cy="78" r="14" fill="#17324D"/>
  <text x="48" y="83" text-anchor="middle" font-family="Arial" font-size="13" font-weight="bold" fill="#FFFFFF">1</text>
  <text x="72" y="83" font-family="Arial" font-size="13" fill="#222B33">step card</text>
  <line x1="230" y1="78" x2="360" y2="78" stroke="#222B33" stroke-width="2"/>
  <path d="M360 68 L378 78 L360 88 Z" fill="#222B33"/>
  <text x="20" y="140" font-family="Arial" font-size="11" fill="#555555">Synthetic symbol specimen for tests.</text>
</svg>
"""


def write_json(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def write_contract_fixture(project: Path, *, with_brief: bool = True) -> dict[str, Path]:
    """Write a complete synthetic compose project fixture."""
    contracts = project / "contracts"
    reference = project / "reference"
    contracts.mkdir(parents=True, exist_ok=True)
    reference.mkdir(parents=True, exist_ok=True)
    paths = {
        "style": contracts / "style_tokens.json",
        "layout": contracts / "layout_skeleton.json",
        "content": contracts / "content.json",
        "brief": reference / "brief.md",
    }
    write_json(paths["style"], style_tokens())
    write_json(paths["layout"], layout_skeleton())
    write_json(paths["content"], content_fixture())
    if with_brief:
        paths["brief"].write_text(brief_markdown(), encoding="utf-8")
    (reference / "A_palette.svg").write_text(ANCHOR_A, encoding="utf-8")
    (reference / "B_layout.svg").write_text(ANCHOR_B, encoding="utf-8")
    (reference / "C_symbols.svg").write_text(ANCHOR_C, encoding="utf-8")
    return paths
