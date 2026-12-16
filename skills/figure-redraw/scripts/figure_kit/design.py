# -*- coding: utf-8 -*-
"""Deterministic design artifacts for figure-compose: style board + wireframe."""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from .builder import DrawioBuilder
from .contracts import compute_accessibility, grayscale_hex
from .export import DrawioNotFoundError, export_diagram
from .manifest import save_json
from .routing import route_slots


def _arc_for(radius: float, w: float, h: float) -> float:
    # drawio arcSize is a percentage of the shorter side; convert a px-like token roughly.
    return max(4.0, min(50.0, radius * 100.0 / max(1.0, min(w, h))))


def render_style_board(style: Mapping[str, Any], out_dir: str | Path, *, name: str = "style_board",
                       export: bool = True, formats: Sequence[str] = ("png", "svg"),
                       drawio_cli: str | None = None) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    roles = style["color_roles"]
    fonts = style["fonts"]
    lines = style["lines"]
    shapes = style["shapes"]
    arrows = style["arrows"]
    textures = style["texture"]
    spacing = style["spacing"]
    bg = roles["background"]
    ink = roles["neutral"]
    primary = roles["primary_accent"]
    secondary = roles["secondary_accent"]
    warning = roles["warning"]
    font = fonts["family"]
    acc = compute_accessibility(style)
    page_w, page_h = 1000, 780
    b = DrawioBuilder(page_w, page_h, diagram_id="style_board", diagram_name="Style board",
                      background=bg, font_family=font)

    # Header
    b.text(40, 22, 920, 44, f"Style board — {style.get('name', 'style')}", fs=26, bold=True,
           color=primary, align="left", id="sb_title")
    refs = ", ".join(str(r.get("ref")) for r in style.get("source_refs") or [])
    b.text(40, 68, 920, 28, f"reference anchors: {refs}   |   font: {font}   |   background {bg}   |   neutral {ink}",
           fs=11.5, color=ink, align="left", id="sb_subtitle")
    b.edge([(40, 102), (960, 102)], color=primary, sw=1.4, id="sb_rule")

    # ---- Cards
    b.rect(40, 124, 440, 590, fill=bg, stroke=ink, sw=1.0, rounded=True, arc=12, id="sb_panel_colors")
    b.text(58, 138, 400, 26, "1  Color roles (semantic → hex)", fs=17, bold=True, color=primary,
           align="left", id="sb_sec_color_roles")
    roles_order = ["background", "primary_accent", "secondary_accent", "neutral", "warning"]
    extra_roles = [k for k in roles if k not in roles_order]
    y = 176
    for role in roles_order + extra_roles:
        hexv = roles[role]
        b.rect(58, y, 120, 38, fill=hexv, stroke=ink, sw=0.8, rounded=True, arc=14,
               id=f"sb_swatch_{role}")
        label = f"{html.escape(role)}<br>{hexv}" + (f"  (gray {grayscale_hex(hexv)})" if role != "background" else "")
        b.text(190, y - 2, 270, 42, label, fs=11.5, color=ink, align="left", html=True,
               id=f"sb_swatch_label_{role}")
        y += 48

    # Palette + grayscale
    y += 6
    b.text(58, y, 400, 24, "Palette swatches + grayscale simulation", fs=15, bold=True, color=primary,
           align="left", id="sb_sec_palette")
    y += 30
    px = 58
    for i, p in enumerate(style.get("palette") or []):
        if not isinstance(p, Mapping):
            continue
        if i and i % 6 == 0:
            px = 58
            y += 74
        if y + 62 > 700:
            break
        b.rect(px, y, 58, 30, fill=p["hex"], stroke=ink, sw=0.6, rounded=False, id=f"sb_pal_{i}")
        b.rect(px, y + 32, 58, 14, fill=grayscale_hex(p["hex"]), stroke=ink, sw=0.4, rounded=False,
               id=f"sb_palgray_{i}")
        plabel = f"{html.escape(str(p.get('name', '')))}<br>{p['hex']}"
        b.text(px, y + 48, 66, 28, plabel, fs=7.6, color=ink, align="center", html=True,
               id=f"sb_pallabel_{i}")
        px += 68

    y = 560
    b.text(58, y, 400, 24, "Accessibility checks (computed, not a certification)", fs=14, bold=True,
           color=primary, align="left", id="sb_sec_access")
    lines_acc = []
    for rec in acc.get("contrast_results", []):
        lines_acc.append(f"{rec['fg_role']} on {rec['bg_role']}: {rec['ratio']}:1 {'PASS' if rec['pass'] else 'FAIL'}")
    lines_acc.append("grayscale pairwise ΔL*: " + ("PASS" if all(r['pass'] for r in acc.get('grayscale_results', [])) else "WARN"))
    b.text(58, y + 26, 400, 86, "<br>".join(html.escape(x) for x in lines_acc[:6]), fs=9.2, color=ink,
           align="left", valign="top", html=True, id="sb_access_text")

    # Right column: typography
    b.rect(500, 124, 460, 590, fill=bg, stroke=ink, sw=1.0, rounded=True, arc=12, id="sb_panel_system")
    b.text(520, 138, 420, 26, "2  Typography hierarchy", fs=17, bold=True, color=primary,
           align="left", id="sb_sec_type")
    sizes = fonts["sizes"]
    weights = fonts.get("weights") or {}
    y = 176
    for idx, (lvl, size) in enumerate(sizes.items()):
        if idx >= 4:
            break
        weight = weights.get(lvl, "normal")
        b.text(520, y, 410, max(26, float(size) * 1.9), f"{lvl.title()} sample — {lvl} {size}pt {weight}",
               fs=float(size), bold=(weight in ("bold", "semibold")), color=ink, align="left",
               id=f"sb_type_{lvl}")
        y += max(36, float(size) * 1.9 + 8)

    y = max(y + 4, 386)
    b.edge([(520, y), (940, y)], color=ink, sw=0.6, id="sb_div1")
    y += 14
    b.text(520, y, 420, 24, "3  Lines, shapes & arrows", fs=16, bold=True, color=primary,
           align="left", id="sb_sec_shapes")
    y += 34
    lw = float(lines.get("width", 1.0))
    for i, (lbl, w) in enumerate((("thin", float(lines.get("thin", max(0.5, lw * 0.5)))), ("regular", lw),
                                  ("heavy", float(lines.get("heavy", lw * 1.6))))):
        xx = 520 + i * 142
        b.edge([(xx, y + 12), (xx + 110, y + 12)], color=primary, sw=w, id=f"sb_line_{lbl}")
        b.text(xx, y + 20, 120, 18, f"{lbl} {w:g}px", fs=9.5, color=ink, align="left", id=f"sb_line_lbl_{lbl}")
    y += 52
    b.edge([(520, y), (720, y)], color=secondary, sw=lw, dashed=True, dash=str(lines.get("dash", "4 3")),
           id="sb_dash")
    b.edge([(735, y), (900, y)], color=ink, sw=lw, end=str(arrows.get("style", "block")),
           end_size=float(arrows.get("size", 6)), id="sb_arrow")
    b.text(520, y + 12, 420, 20, f"dashed [{lines.get('dash')}]  •  arrow {arrows.get('style')} size {arrows.get('size')}",
           fs=9.5, color=ink, align="left", id="sb_line_note")
    y += 48
    rad = float(shapes.get("corner_radius", 8))
    b.rect(520, y, 126, 56, fill=roles["background"], stroke=primary, sw=float(shapes.get("stroke_width", lw)),
           rounded=bool(shapes.get("rounded", True)), arc=_arc_for(rad, 126, 56), id="sb_shape_sample")
    b.text(520, y + 18, 126, 20, f"radius {rad:g}px", fs=11, color=ink, id="sb_shape_text")
    b.rect(664, y, 126, 56, fill=warning, stroke=ink, sw=0.8, rounded=True, arc=16, id="sb_warning_sample")
    b.text(664, y + 12, 126, 32, "warning / attention", fs=10.5, bold=True, color=bg, id="sb_warning_text")
    b.text(808, y + 6, 130, 50, f"flat texture\ngradient={textures.get('gradient')}\nshadow={textures.get('shadow')}",
           fs=9.6, color=ink, align="left", id="sb_texture_note")
    y += 80
    b.text(520, y, 420, 42, f"spacing  grid={spacing.get('grid')}  padding={spacing.get('padding')}  "
                            f"gap={spacing.get('gap')}  safe_margin={spacing.get('safe_margin')}",
           fs=10.5, color=ink, align="left", id="sb_spacing_note")
    if style.get("do_not_borrow"):
        b.text(520, y + 46, 420, 34, "do-not-borrow: " + "; ".join(style["do_not_borrow"])[:150],
               fs=9.5, color=ink, align="left", id="sb_do_not_borrow")

    # Footer
    b.text(40, 730, 920, 28,
           "Style board generated by figure-kit — confirm colors, type, line/shape grammar before wireframe/variants. "
           "Template transfer borrows abstract style conventions only.",
           fs=10.5, color=ink, align="left", id="sb_footer")

    drawio_path = b.save(out / f"{name}.drawio")
    export_result = None
    exported_files: dict[str, str] = {}
    if export:
        try:
            export_result = export_diagram(drawio_path, out, basename=name, formats=formats, embed=False,
                                           drawio_cli=drawio_cli)
            exported_files = export_result["files"]
        except DrawioNotFoundError as exc:
            export_result = {"ok": False, "error": str(exc)}
    result = {"ok": True, "drawio": str(drawio_path), "exports": exported_files,
              "accessibility": acc, "export": export_result}
    save_json(out / f"{name}.json", result)
    return result


def render_wireframe(layout: Mapping[str, Any], content: Mapping[str, Any] | None, out_dir: str | Path, *,
                     name: str = "wireframe", export: bool = True, formats: Sequence[str] = ("png", "svg"),
                     drawio_cli: str | None = None) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    canvas = layout["canvas"]
    cw, ch = float(canvas["width"]), float(canvas["height"])
    font = "Arial"
    b = DrawioBuilder(cw, ch, diagram_id="wireframe", diagram_name="Graybox wireframe",
                      background="#FFFFFF", font_family=font)
    panel_fill, panel_stroke = "#EDEDED", "#666666"
    slot_fill, slot_stroke = "#FAFAFA", "#333333"
    ink, muted = "#111111", "#555555"
    content = content or {}
    modules = content.get("modules") if isinstance(content.get("modules"), list) else []
    anns = content.get("annotations") if isinstance(content.get("annotations"), list) else []
    ds = content.get("data_slots") if isinstance(content.get("data_slots"), list) else []

    # canvas margin frame
    margin = float((layout.get("constraints") or {}).get("margin", 24) or 0)
    b.rect(margin / 2, margin / 2, cw - margin, ch - margin, fill="#FFFFFF", stroke="#BBBBBB", sw=0.8,
           dashed=True, dash="4 3", id="wf_safe_frame")
    for p in layout.get("panels") or []:
        x, y, w, h = p["bbox"]
        b.rect(x, y, w, h, fill=panel_fill, stroke=panel_stroke, sw=1.2, rounded=True, arc=6,
               id=f"wf_panel_{p['id']}")
        b.text(x + 12, y + 8, max(40, w - 24), 22, f"panel {p['id']} · {p['role']} · order {p['reading_order']} · cap {p['capacity']}",
               fs=11, bold=True, color=muted, align="left", id=f"wf_panel_lbl_{p['id']}")
    for s in layout.get("slots") or []:
        x, y, w, h = s["bbox"]
        b.rect(x, y, w, h, fill=slot_fill, stroke=slot_stroke, sw=1.1, rounded=True, arc=8, dashed=True,
               dash="5 3", id=f"wf_slot_{s['id']}")
        assigned = [m for m in modules if isinstance(m, dict) and m.get("slot_id") == s["id"]]
        assigned += [a for a in anns if isinstance(a, dict) and a.get("slot_id") == s["id"]]
        assigned += [d for d in ds if isinstance(d, dict) and d.get("slot_id") == s["id"]]
        header = f"{s['id']} [{s.get('type', '?')}] max {s.get('max_items')} item(s)"
        if assigned:
            labels = []
            for m in assigned:
                if "label" in m:
                    labels.append(str(m["label"]))
                elif "text" in m:
                    labels.append(str(m["text"]))
                elif "values" in m:
                    labels.append(f"{m.get('label')} (illustrative)")
            body = "\n".join(labels[:3])
        else:
            body = s.get("placeholder") or "(empty)"
        b.text(x + 8, y + 6, w - 16, 18, header, fs=9.2, bold=True, color=muted, align="left",
               id=f"wf_slot_hdr_{s['id']}")
        b.text(x + 8, y + 24, w - 16, max(16, h - 30), body, fs=12.5, color=ink, align="center",
               id=f"wf_slot_body_{s['id']}")
    slot_boxes = {s["id"]: s["bbox"] for s in layout.get("slots") or []}
    all_slot_boxes = [(s["id"], s["bbox"]) for s in layout.get("slots") or []]
    for i, f in enumerate(layout.get("flow") or []):
        a, c = slot_boxes.get(f.get("from")), slot_boxes.get(f.get("to"))
        if not a or not c:
            continue
        obstacles = [bb for sid, bb in all_slot_boxes if sid not in (f.get("from"), f.get("to"))]
        pts = route_slots(a, c, obstacles, pad=10, canvas=(cw, ch))
        b.edge(pts, color="#444444", sw=1.2, end="block", end_size=5, dashed=(f.get("kind") == "dashed"),
               rounded=1, id=f"wf_flow_{i + 1}", hint=f"flow_{i + 1}")
    b.text(margin / 2 + 8, 6, cw - margin - 16, 20,
           "GRAYBOX WIREFRAME — layout/slot/capacity confirmation only (no final style). "
           "Numbers in boxes are slot ids; arrows follow layout flow.",
           fs=10, color=muted, align="center", id="wf_caption")
    drawio_path = b.save(out / f"{name}.drawio")
    export_result = None
    exported_files: dict[str, str] = {}
    if export:
        try:
            export_result = export_diagram(drawio_path, out, basename=name, formats=formats, embed=False,
                                           drawio_cli=drawio_cli)
            exported_files = export_result["files"]
        except DrawioNotFoundError as exc:
            export_result = {"ok": False, "error": str(exc)}
    result = {"ok": True, "drawio": str(drawio_path), "exports": exported_files, "export": export_result}
    save_json(out / f"{name}.json", result)
    return result
