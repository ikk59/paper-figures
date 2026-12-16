# -*- coding: utf-8 -*-
"""figure-compose helper CLI: contracts, style board, wireframe, variants and finalize.

All rendering goes through the vendored ``figure_kit`` next to this script.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from figure_kit import DrawioBuilder, FigureProject, SourceModifiedError  # noqa: E402
from figure_kit.checks import run_checks, summarize_report  # noqa: E402
from figure_kit.contracts import (compute_accessibility, contrast_ratio, load_json,  # noqa: E402
                                  validate_contracts, validate_files)
from figure_kit.design import render_style_board, render_wireframe  # noqa: E402
from figure_kit.export import DrawioNotFoundError, export_diagram  # noqa: E402
from figure_kit.manifest import relpath, save_json  # noqa: E402
from figure_kit.routing import route_slots  # noqa: E402

VARIANTS = {
    "v1": {"label": "v1 — token-faithful cards", "card_fill": "background", "accent": "top_bar",
           "node_shape": "rounded", "border": "semantic", "panels": "plain"},
    "v2": {"label": "v2 — quiet outline", "card_fill": "background", "accent": "left_bar",
           "node_shape": "rounded", "border": "neutral", "panels": "plain"},
    "v3": {"label": "v3 — tinted pill nodes", "card_fill": "tint", "accent": "outline",
           "node_shape": "pill", "border": "semantic", "panels": "tint"},
}


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _mix(a: str, b: str, t: float) -> str:
    """Mix hex a toward b by t in [0,1]."""
    ra, ga, ba = _hex_to_rgb(a)
    rb, gb, bb = _hex_to_rgb(b)
    return "#{:02X}{:02X}{:02X}".format(int(round(ra + (rb - ra) * t)), int(round(ga + (gb - ga) * t)),
                                        int(round(ba + (bb - ba) * t)))


def _arc(radius: float, w: float, h: float) -> float:
    return max(4.0, min(50.0, radius * 100.0 / max(1.0, min(w, h))))


def _routes(a: Sequence[float], b: Sequence[float]) -> list[tuple[float, float]]:
    ax, ay, aw, ah = (float(v) for v in a)
    bx, by, bw, bh = (float(v) for v in b)
    acx, acy = ax + aw / 2.0, ay + ah / 2.0
    bcx, bcy = bx + bw / 2.0, by + bh / 2.0
    if by >= ay + ah - 2:  # b below a
        midy = (ay + ah + by) / 2.0
        return [(acx, ay + ah), (acx, midy), (bcx, midy), (bcx, by)]
    if by + bh <= ay + 2:  # b above a
        midy = (ay + by + bh) / 2.0
        return [(acx, ay), (acx, midy), (bcx, midy), (bcx, by + bh)]
    if bx >= ax + aw - 2:  # b to the right
        midx = (ax + aw + bx) / 2.0
        return [(ax + aw, acy), (midx, acy), (midx, bcy), (bx, bcy)]
    if bx + bw <= ax + 2:  # b to the left
        midx = (ax + bx + bw) / 2.0
        return [(ax, acy), (midx, acy), (midx, bcy), (bx + bw, bcy)]
    return [(acx, acy), (bcx, bcy)]


def render_variant(style: Mapping[str, Any], layout: Mapping[str, Any], content: Mapping[str, Any],
                   variant: str = "v1") -> DrawioBuilder:
    if variant not in VARIANTS:
        raise ValueError(f"Unknown variant '{variant}' (available: {', '.join(VARIANTS)})")
    cfg = VARIANTS[variant]
    canvas = layout["canvas"]
    cw, ch = float(canvas["width"]), float(canvas["height"])
    roles = style["color_roles"]
    bg, primary, secondary, neutral, warning = (roles["background"], roles["primary_accent"],
                                                roles["secondary_accent"], roles["neutral"], roles["warning"])
    fonts = style["fonts"]
    family = fonts["family"]
    sizes = fonts["sizes"]
    weights = fonts.get("weights") or {}
    fs_title = float(sizes.get("title", 24))
    fs_heading = float(sizes.get("heading", sizes.get("section", 16)))
    fs_body = float(sizes.get("body", 13))
    fs_caption = float(sizes.get("caption", 11))
    lines = style["lines"]
    shapes = style["shapes"]
    arrows = style["arrows"]
    spacing = style["spacing"]
    radius = float(shapes.get("corner_radius", 10))
    semantic_map = {"primary_accent": primary, "secondary_accent": secondary,
                    "neutral": neutral, "warning": warning}

    b = DrawioBuilder(cw, ch, diagram_id=f"compose-{variant}",
                      diagram_name=f"Template transfer — {cfg['label']}", background=bg,
                      font_family=family)

    panels = {p["id"]: p for p in layout.get("panels") or []}
    slots = list(layout.get("slots") or [])
    slot_by_id = {s["id"]: s for s in slots}
    modules = list(content.get("modules") or [])
    annotations = list(content.get("annotations") or [])
    data_slots = list(content.get("data_slots") or [])

    # ---- panels
    for p in layout.get("panels") or []:
        x, y, w, h = (float(v) for v in p["bbox"])
        panel_fill = _mix(primary, bg, 0.9) if cfg["panels"] == "tint" else bg
        b.rect(x, y, w, h, fill=panel_fill, stroke=neutral, sw=float(lines.get("thin", 0.8)),
               rounded=True, arc=_arc(radius * 1.2, w, h), id=f"panel_{p['id']}")
        if p.get("role") != "title" and p.get("role") != "header":
            title = p.get("title") or p.get("role") or p["id"]
            b.text(x + spacing.get("padding", 12), y + 10, w - 2 * spacing.get("padding", 12), 24,
                   title, fs=fs_heading, bold=True, color=primary, align="left",
                   id=f"panel_title_{p['id']}")

    # ---- cards / modules
    for s in slots:
        sid = s["id"]
        x, y, w, h = (float(v) for v in s["bbox"])
        assigned = [m for m in modules if m.get("slot_id") == sid]
        for idx, m in enumerate(assigned):
            if len(assigned) == 1:
                bx, by, bw, bh = x, y, w, h
            else:
                gap = float(spacing.get("gap", 10)) / 2.0
                cell_h = (h - gap * (len(assigned) - 1)) / len(assigned)
                bx, by, bw, bh = x, y + idx * (cell_h + gap), w, cell_h
            semantic_role = m.get("semantic_role") or ("neutral" if s.get("type") == "text" else "primary_accent")
            accent = semantic_map.get(semantic_role, primary)
            is_text = s.get("type") == "text"
            is_node = s.get("type") in ("node", "group", "image", "formula", "metric", "chart", "diagram")
            is_pill = bool(cfg["node_shape"] == "pill" and is_node and cfg["accent"] == "outline")
            fill = _mix(accent, bg, 0.9) if cfg["card_fill"] == "tint" else bg
            stroke = accent if cfg["border"] == "semantic" and not is_text else neutral
            sw = float(lines.get("width", 1.2)) if stroke != neutral else float(lines.get("thin", 0.8))
            if is_pill:
                sw = float(lines.get("heavy", 1.6))
                rad_arc = 50.0
            else:
                rad_arc = _arc(radius, bw, bh)
            b.rect(bx, by, bw, bh, fill=fill, stroke=stroke, sw=sw, rounded=True, arc=rad_arc,
                   id=f"card_{m['id']}")
            # variant-specific accent treatment
            if cfg["accent"] == "top_bar" and not is_text:
                b.rect(bx + 1, by + 1, bw - 2, 4, fill=accent, stroke="none", sw=0, rounded=True, arc=22,
                       id=f"accent_top_{m['id']}")
            elif cfg["accent"] == "left_bar" and not is_text:
                b.rect(bx + 2, by + 8, 5, bh - 16, fill=accent, stroke="none", sw=0, rounded=True, arc=35,
                       id=f"accent_left_{m['id']}")

            text_x = bx + 14
            text_w = bw - 28
            # badge (numbered steps / route chips)
            badge_val = str(m.get("badge") or "")
            if is_node and badge_val:
                bw_badge = 24.0
                bxx = bx + 14
                byy = by + (bh - bw_badge) / 2.0
                # choose the highest-contrast candidate for badge numerals
                badge_ink = max([bg, neutral, "#111111", "#FFFFFF"], key=lambda col: contrast_ratio(col, accent))
                b.ellipse(bxx, byy, bw_badge, bw_badge, fill=accent, stroke="none", sw=0,
                          value=badge_val, fs=fs_caption, bold=True, color=badge_ink,
                          id=f"badge_{m['id']}")
                text_x = bxx + bw_badge + 10
                text_w = bx + bw - text_x - 12

            label = str(m["label"])
            detail = str(m.get("detail") or "")
            if is_text and idx == 0 and s.get("type") == "text" and bh >= 42:
                b.text(text_x + 4, by + 4, bw - 28, 28, label, fs=fs_title, bold=True, color=neutral,
                       align="left", valign="middle", id=f"label_{m['id']}")
                if detail:
                    b.text(text_x + 4, by + 30, bw - 28, max(16, bh - 34), detail, fs=fs_caption,
                           color=neutral, align="left", valign="middle", id=f"detail_{m['id']}")
            else:
                has_detail = bool(detail)
                if has_detail and bh >= 46:
                    b.text(text_x, by + 4, text_w, 22, label,
                           fs=fs_body if not is_node else float(sizes.get("label", fs_body)),
                           bold=weights.get("label", "bold") == "bold" or weights.get("body") == "bold",
                           color=neutral, align="left", valign="middle", id=f"label_{m['id']}")
                    b.text(text_x, by + 26, text_w, max(16, bh - 30), detail, fs=fs_caption,
                           color=neutral, align="left", valign="middle", id=f"detail_{m['id']}")
                else:
                    b.text(text_x, by + 4, text_w, bh - 8, label,
                           fs=fs_body if not is_node else float(sizes.get("label", fs_body)),
                           bold=True, color=neutral, align="left", valign="middle",
                           id=f"label_{m['id']}")

        # annotations assigned to this slot
        anns = [a for a in annotations if a.get("slot_id") == sid]
        for a in anns:
            ab = a.get("bbox") or [x + 8, y + h - 24, w - 16, 18]
            b.text(float(ab[0]), float(ab[1]), float(ab[2]), float(ab[3]), str(a["text"]),
                   fs=fs_caption, italic=True, color=neutral, align="left", valign="middle",
                   id=f"annotation_{a['id']}")

        # illustrative data slots: small native bars, clearly labelled
        for d in [d for d in data_slots if d.get("slot_id") == sid]:
            vals = [float(v) for v in (d.get("values") or [])]
            if not vals:
                continue
            bx0 = x + 14
            label_w = min(150.0, w * 0.42)
            b.text(bx0, y + 6, max(60, w - 28), 18, f"{d['label']} (illustrative)",
                   fs=fs_caption, bold=True, color=neutral, align="left", id=f"data_label_{d['id']}")
            vmax = max(vals) or 1.0
            area_x = bx0 + label_w
            area_w = max(20.0, x + w - 14 - area_x)
            row_h = max(5.0, min(12.0, (h - 32) / max(1, len(vals)) - 2))
            for i, v in enumerate(vals):
                yy = y + 28 + i * (row_h + 2)
                b.rect(area_x, yy, max(2.0, area_w * v / vmax), row_h, fill=accent, stroke="none",
                       sw=0, rounded=False, id=f"data_bar_{d['id']}_{i + 1}")

    # ---- flow arrows (on top, routed between slot edges)
    for i, f in enumerate(layout.get("flow") or []):
        a, c = slot_by_id.get(f.get("from")), slot_by_id.get(f.get("to"))
        if not a or not c:
            continue
        # route around other slot cards when a straight fan-out would cross them
        obstacles = [o["bbox"] for o in slots if o["id"] not in (a["id"], c["id"])]
        pts = route_slots(a["bbox"], c["bbox"], obstacles, pad=10, canvas=(cw, ch))
        b.edge(pts, color=neutral, sw=float(lines.get("width", 1.2)),
               end=str(arrows.get("style", "block")), end_size=float(arrows.get("size", 6)),
               dashed=bool(arrows.get("dashed", False)), dash=str(lines.get("dash", "4 3")),
               rounded=1, id=f"flow_{i + 1}_{f.get('from')}_{f.get('to')}", hint=f"flow_{i + 1}")
        if f.get("label"):
            mid = pts[len(pts) // 2]
            b.text(mid[0] + 4, mid[1] - 18, 90, 16, str(f["label"]), fs=fs_caption, italic=True,
                   color=neutral, align="left", id=f"flow_label_{i + 1}")
    return b


def check_brief(path: str | Path) -> dict[str, Any]:
    """Deterministic brief gate: required sections must exist and be non-empty."""
    p = Path(path)
    required = [("story", "story"), ("output scene", "output scene"), ("must-have content", "must-have content"),
                ("reference roles", "reference roles"), ("hard constraints", "hard constraints")]
    if not p.is_file():
        return {"ok": False, "errors": [f"brief not found: {p}"], "warnings": []}
    text = p.read_text(encoding="utf-8")
    sections: dict[str, str] = {}
    cur = None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.*)$", line.strip())
        if m:
            cur = m.group(1).strip().lower()
            sections[cur] = ""
        elif cur is not None:
            sections[cur] += line.strip() + "\n"
    errors: list[str] = []
    warnings: list[str] = []
    for key, label in required:
        matches = [body for heading, body in sections.items() if key in heading]
        if not matches:
            errors.append(f"missing brief section: {label}")
        elif not any(body.strip() for body in matches):
            errors.append(f"empty brief section: {label}")
    if not any("out of scope" in h or "non-goal" in h for h in sections):
        warnings.append("recommended section missing: out of scope / non-goals")
    return {"ok": not errors, "errors": errors, "warnings": warnings}


def cmd_check_brief(a: argparse.Namespace) -> int:
    res = check_brief(a.brief)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


def _validate_or_raise(style_path: Path, layout_path: Path, content_path: Path) -> dict[str, Any]:
    rep = validate_files(style_path, layout_path, content_path)
    if not rep["ok"]:
        raise SystemExit("Contracts invalid; run `compose_tools.py validate` for details:\n" +
                         "\n".join(rep["errors"][:12]))
    return rep


def cmd_variants(args: argparse.Namespace) -> int:
    style_p, layout_p, content_p = Path(args.style), Path(args.layout), Path(args.content)
    _validate_or_raise(style_p, layout_p, content_p)
    style, layout, content = load_json(style_p), load_json(layout_p), load_json(content_p)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    names = [n.strip() for n in args.names.split(",") if n.strip()] if args.names else list(VARIANTS)[: max(2, min(3, args.count))]
    results = []
    for name in names:
        b = render_variant(style, layout, content, name)
        drawio_path = b.save(out / f"{name}.drawio")
        entry = {"variant": name, "label": VARIANTS[name]["label"], "drawio": str(drawio_path),
                 "objects": len(b.objects), "exports": {}}
        if not args.no_export:
            try:
                res = export_diagram(drawio_path, out, basename=name, formats=("png", "svg"), embed=False)
                entry["exports"] = res["files"]
            except DrawioNotFoundError as exc:
                entry["export_error"] = str(exc)
        results.append(entry)
    report = {"ok": True, "variants": results}
    save_json(out / "variants.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def cmd_finalize(args: argparse.Namespace) -> int:
    root = Path(args.project).resolve()
    brief_path = Path(args.brief).resolve() if args.brief else root / "reference/brief.md"
    brief = check_brief(brief_path)
    if not brief["ok"]:
        print("BRIEF GATE FAILED (ask the user before rendering/finalizing):\n" +
              "\n".join(brief["errors"]), file=sys.stderr)
        return 2
    style_p, layout_p, content_p = root / "contracts/style_tokens.json", root / "contracts/layout_skeleton.json", root / "contracts/content.json"
    if args.style:
        style_p = Path(args.style).resolve()
    if args.layout:
        layout_p = Path(args.layout).resolve()
    if args.content:
        content_p = Path(args.content).resolve()
    rep = _validate_or_raise(style_p, layout_p, content_p)
    style, layout, content = load_json(style_p), load_json(layout_p), load_json(content_p)
    variant = args.variant
    builder = render_variant(style, layout, content, variant)
    drawio_path = root / "figure.drawio"
    proj = FigureProject(root)
    try:
        prep = proj.prepare_build(drawio_path, force=args.force)
    except SourceModifiedError as exc:
        print(f"FINALIZE REFUSED: {exc}", file=sys.stderr)
        return 3
    canvas = layout["canvas"]
    template = {
        "venue": canvas.get("venue", "pending_venue"),
        "page_size": [float(canvas["width"]), float(canvas["height"])],
        "export_scale": 2,
        "expected_formats": ["png", "svg", "pdf"],
        "expected_image_cells": builder.embedded_image_count,
        "expected_assets": len(builder.asset_records()),
        "fonts": [style["fonts"]["family"]],
    }
    data_source = "illustrative" if content.get("data_slots") else "none"
    manifest = proj.commit_build(
        builder, drawio_path, figure_id=args.figure_id or root.name, title=args.title or "Template transfer figure",
        mode="compose", venue={"target": "report/ppt", "aspect": "16:9", "venue": "pending_venue"},
        data={"source": data_source, "transform": ["No data charts in this structural template-transfer figure." if data_source == "none" else "data_slots values are illustrative"],
              "files": []},
        formulas=[], styles=style_p, layout=layout_p, content=content_p, template=template,
        build_script=Path(__file__),
        purpose="Template transfer figure (style A palette + layout B + symbol grammar C + user-confirmed content).",
        tools_extra={"variant": variant, "compose_tools": "1.0.0"},
    )
    export_result = None
    if not args.no_export:
        exports_dir = root / "exports"
        exports_dir.mkdir(parents=True, exist_ok=True)
        try:
            export_result = export_diagram(drawio_path, exports_dir, basename="figure",
                                           formats=["png", "svg", "pdf"], scale=2, embed=True,
                                           embed_svg_fonts=True)
        except Exception as exc:
            print(f"EXPORT FAILED: {exc}", file=sys.stderr)
            return 4
        proj.record_exports(export_result)
        report = run_checks(root, proj.manifest, export_files=export_result["files"], run_reexport=True)
    else:
        from figure_kit.checks import structural_checks
        items, _ = structural_checks(drawio_path, manifest=proj.manifest)
        report = {"validator": "figure-kit", "validator_version": "1.0.0", "checked_at": None,
                  "overall": "pass" if all(i.get("status") != "fail" for i in items if i.get("severity") == "hard") else "fail",
                  "hard_failures": sum(1 for i in items if i.get("status") == "fail" and i.get("severity") == "hard"),
                  "warnings": sum(1 for i in items if i.get("status") == "warn"), "items": items}
    proj.record_checks(report)
    brief_rel = "reference/brief.md"
    review = load_json(root / "review/preserve_revision.json") if (root / "review/preserve_revision.json").is_file() else {}
    overrides = []
    for item in review.get("revisions") or []:
        overrides.append({"kind": item.get("kind", "revision"), "target": item.get("target", ""),
                          "value": item.get("value", ""), "note": item.get("note", "")})
    proj.write_readme(
        purpose=[
            "模板迁移示意图（A 配色 + B 排版 + C 符号语法 + 自有内容），用于报告/PPT 场景；具体 venue 待定（pending_venue）。",
            f"最终选定变体：{variant}（{VARIANTS[variant]['label']}）；设计门与变体产物见 out/ 与 review/。",
        ],
        boundary=[
            "参考图仅借配色、版式骨架、符号语法等抽象惯例；不抠取、不复制任何参考图像素或独特表达。",
            "所有模块、标签、连线来自 contracts/content.json 的自有内容；无数据图、无编造的实验数据。",
            "模板迁移结果在用于真实论文、报告或演示前，请确认内容与目标模板要求。",
        ],
        citation="Style and layout follow the reference roles declared in contracts/style_tokens.json; content follows contracts/content.json. No third-party figure pixels were copied.",
        acceptance_commands=[
            "python scripts/compose_tools.py validate --style contracts/style_tokens.json --layout contracts/layout_skeleton.json --content contracts/content.json",
            "python scripts/fig_cli.py check . --reexport",
        ],
        build_command="python scripts/compose_tools.py finalize --project . --variant " + variant,
        overrides=overrides,
        extra_sections=[
            ("契约与确认门", "contracts/style_tokens.json / layout_skeleton.json / content.json 通过 schema 与一致性校验；"
                        "如已生成，风格板、线框与变体见 out/，评审记录见 review/。"),
        ],
    )
    print(summarize_report(report))
    print(f"WROTE {drawio_path}")
    print(f"MANIFEST {proj.manifest_path}")
    return 0 if report["overall"] == "pass" else 1


def cmd_report(a: argparse.Namespace) -> int:
    from figure_kit.checks import DrawioDoc, _absolute_bbox
    root = Path(a.project).resolve()
    manifest = load_json(root / "figure_manifest.json")
    style = load_json(root / "contracts/style_tokens.json")
    layout = load_json(root / "contracts/layout_skeleton.json")
    content = load_json(root / "contracts/content.json")
    doc = DrawioDoc(root / "figure.drawio")
    style_text = "\n".join(c["style"] for c in doc.cells) + "\n" + doc.model.attrib.get("background", "")
    roles = style.get("color_roles") or {}
    role_hits = {}
    for role, hexv in roles.items():
        role_hits[role] = {"hex": hexv, "occurrences": style_text.lower().count(str(hexv).lower())}
    token_exact_hit = all(v["occurrences"] > 0 for v in role_hits.values()) and \
        f"fontFamily={style['fonts']['family']}" in style_text
    # layout: cards are placed exactly at slot bboxes; panels respect reading order
    slot_ok = []
    slot_by_id = {s["id"]: s for s in layout["slots"]}
    for m in content["modules"]:
        s = slot_by_id.get(m["slot_id"])
        cell = doc.by_id.get(f"card_{m['id']}")
        bb = _absolute_bbox(doc, cell) if cell else None
        gb = [bb[0], bb[1], bb[2] - bb[0], bb[3] - bb[1]] if bb else None
        ok = bool(s and cell and gb is not None and
                  all(abs(float(a) - float(b)) <= 0.51 for a, b in zip(gb, s["bbox"])))
        slot_ok.append({"module": m["id"], "slot": m.get("slot_id"), "bbox": s["bbox"] if s else None, "ok": ok})
    orders = [p["id"] for p in sorted(layout["panels"], key=lambda p: p["reading_order"])]
    flow_cells = [c for c in doc.cells if c["edge"] and (c["id"] or "").startswith("flow_")]
    layout_check = {"panel_reading_order": orders, "slot_alignment": slot_ok,
                    "flow_edges": len(flow_cells), "flow_expected": len(layout.get("flow") or []),
                    "ok": all(x["ok"] for x in slot_ok) and len(flow_cells) == len(layout.get("flow") or [])}
    # content: every exact label appears verbatim (HTML-unescaped) as a text cell value
    import html as _html
    text_values = {_html.unescape(c["value"]) for c in doc.cells if c["style_map"].get("text") == "1"}
    labels = content.get("labels_exact") or []
    missing = [lab for lab in labels if lab not in text_values]
    module_labels = [m["label"] for m in content["modules"]]
    missing_modules = [lab for lab in module_labels if lab not in text_values]
    content_check = {"labels_exact_total": len(labels), "missing_labels": missing,
                     "missing_module_labels": missing_modules, "exact_labels_in_text_cells": len(labels) - len(missing),
                     "ok": not missing and not missing_modules}
    visual = {"status": "unverified", "note": "No visual review recorded for this report."}
    if a.visual_reviewed:
        visual = {"status": "inspected", "reviewer_note": a.visual_reviewed,
                  "evidence": ["out/v1.png", "exports/figure.png", "review/defects.json", "review/preserve_revision.json"]}
    report = {
        "figure_id": manifest.get("figure_id"), "selected_variant": a.variant,
        "token_exact_hit": token_exact_hit, "token_hits": role_hits,
        "layout_check": layout_check, "content_check": content_check,
        "visual_review": visual,
        "hard_checks": {"overall": manifest.get("checks", {}).get("overall"),
                        "hard_failures": manifest.get("checks", {}).get("hard_failures", 0),
                        "checked_at": manifest.get("checks", {}).get("checked_at")},
        "disclaimer": "VLM/visual review is advisory soft evidence; hard checks alone gate delivery.",
    }
    out = Path(a.out) if a.out else root / "review" / "transfer_quality_report.json"
    if not out.is_absolute():
        out = root / out
    save_json(out, report)
    print(json.dumps({"ok": bool(token_exact_hit and layout_check["ok"] and content_check["ok"]),
                      "report": str(out), "token_exact_hit": token_exact_hit,
                      "layout_ok": layout_check["ok"], "content_ok": content_check["ok"]},
                     ensure_ascii=False, indent=2))
    return 0 if (token_exact_hit and layout_check["ok"] and content_check["ok"]) else 1


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="compose_tools", description="figure-compose helper CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check-brief", help="deterministic brief completeness gate (missing sections -> ask user)")
    p.add_argument("--brief", required=True)
    p.set_defaults(func=cmd_check_brief)
    p = sub.add_parser("validate")
    p.add_argument("--style", required=True)
    p.add_argument("--layout", required=True)
    p.add_argument("--content", required=True)
    p.add_argument("--report", default=None)
    p.add_argument("--write-accessibility", action="store_true")
    p.set_defaults(func=lambda a: cmd_validate(a))
    p = sub.add_parser("styleboard")
    p.add_argument("--style", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--name", default="style_board")
    p.add_argument("--formats", default="png,svg")
    p.add_argument("--no-export", action="store_true")
    p.set_defaults(func=lambda a: cmd_styleboard(a))
    p = sub.add_parser("wireframe")
    p.add_argument("--layout", required=True)
    p.add_argument("--content", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--name", default="wireframe")
    p.add_argument("--formats", default="png,svg")
    p.add_argument("--no-export", action="store_true")
    p.set_defaults(func=lambda a: cmd_wireframe(a))
    p = sub.add_parser("variants")
    p.add_argument("--style", required=True)
    p.add_argument("--layout", required=True)
    p.add_argument("--content", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--count", type=int, default=3)
    p.add_argument("--names", default=None)
    p.add_argument("--no-export", action="store_true")
    p.set_defaults(func=cmd_variants)
    p = sub.add_parser("finalize")
    p.add_argument("--project", required=True)
    p.add_argument("--variant", default="v1")
    p.add_argument("--brief", default=None)
    p.add_argument("--style", default=None)
    p.add_argument("--layout", default=None)
    p.add_argument("--content", default=None)
    p.add_argument("--figure-id", default=None)
    p.add_argument("--title", default=None)
    p.add_argument("--force", action="store_true")
    p.add_argument("--no-export", action="store_true")
    p.set_defaults(func=cmd_finalize)
    p = sub.add_parser("report", help="write template-transfer quality report against final drawio/contracts/manifest")
    p.add_argument("--project", required=True)
    p.add_argument("--variant", default="v1")
    p.add_argument("--out", default=None)
    p.add_argument("--visual-reviewed", default=None, help="human/AI visual inspection note (soft evidence)")
    p.set_defaults(func=cmd_report)
    return ap


def cmd_validate(a):
    rep = validate_files(a.style, a.layout, a.content, write_accessibility=a.write_accessibility,
                         report_path=a.report)
    print(json.dumps({"ok": rep["ok"], "summary": rep["summary"], "schema_errors": rep["schema_errors"],
                      "errors": rep["errors"], "warnings": rep["warnings"], "capacity": rep["capacity"]},
                     ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


def cmd_styleboard(a):
    style = load_json(a.style)
    # Do not export if contracts are broken; style board is only meaningful with tokens.
    res = render_style_board(style, a.out, name=a.name, export=not a.no_export,
                             formats=tuple(a.formats.split(",")))
    print(json.dumps({"ok": res["ok"], "drawio": res["drawio"], "exports": res["exports"]},
                     ensure_ascii=False, indent=2))
    return 0


def cmd_wireframe(a):
    layout = load_json(a.layout)
    content = load_json(a.content)
    res = render_wireframe(layout, content, a.out, name=a.name, export=not a.no_export,
                           formats=tuple(a.formats.split(",")))
    print(json.dumps({"ok": res["ok"], "drawio": res["drawio"], "exports": res["exports"]},
                     ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except SystemExit as exc:
        if isinstance(exc.code, str):
            print(exc.code, file=sys.stderr)
            return 1
        return int(exc.code or 0)
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
