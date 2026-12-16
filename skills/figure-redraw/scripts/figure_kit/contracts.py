# -*- coding: utf-8 -*-
"""Contract (JSON Schema) validation, consistency and accessibility checks."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Mapping, Sequence

from .manifest import load_json

SCHEMA_DIR = Path(__file__).resolve().parent / "schemas"
SCHEMA_FILES = {
    "style": "style_tokens.schema.json",
    "layout": "layout_skeleton.schema.json",
    "content": "content.schema.json",
    "manifest": "figure_manifest.schema.json",
}
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


# ---------------------------------------------------------------------------
# minimal JSON Schema validator (subset used by the bundled schemas)
# ---------------------------------------------------------------------------

def _type_ok(value: Any, typ: str) -> bool:
    if typ == "object":
        return isinstance(value, dict)
    if typ == "array":
        return isinstance(value, list)
    if typ == "string":
        return isinstance(value, str)
    if typ == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if typ == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if typ == "boolean":
        return isinstance(value, bool)
    if typ == "null":
        return value is None
    return True


def validate_schema(instance: Any, schema: Mapping[str, Any], path: str = "$") -> list[str]:
    """Validate against the JSON-Schema subset used in ``schemas/*.json``."""
    errors: list[str] = []
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(instance, t) for t in types):
            errors.append(f"{path}: expected type {types}, got {type(instance).__name__}")
            return errors
    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: must equal {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: must be one of {schema['enum']!r}, got {instance!r}")
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: shorter than minLength {schema['minLength']}")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: longer than maxLength {schema['maxLength']}")
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            errors.append(f"{path}: does not match pattern {schema['pattern']!r}: {instance!r}")
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {instance} < minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: {instance} > maximum {schema['maximum']}")
        if "exclusiveMinimum" in schema and instance <= schema["exclusiveMinimum"]:
            errors.append(f"{path}: {instance} <= exclusiveMinimum {schema['exclusiveMinimum']}")
        if "exclusiveMaximum" in schema and instance >= schema["exclusiveMaximum"]:
            errors.append(f"{path}: {instance} >= exclusiveMaximum {schema['exclusiveMaximum']}")
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: more than {schema['maxItems']} items")
        if "items" in schema:
            for i, v in enumerate(instance):
                errors.extend(validate_schema(v, schema["items"], f"{path}[{i}]"))
    if isinstance(instance, dict):
        if "minProperties" in schema and len(instance) < schema["minProperties"]:
            errors.append(f"{path}: fewer than {schema['minProperties']} properties")
        if "maxProperties" in schema and len(instance) > schema["maxProperties"]:
            errors.append(f"{path}: more than {schema['maxProperties']} properties")
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: missing required property '{key}'")
        props = schema.get("properties", {})
        addl = schema.get("additionalProperties", True)
        for key, value in instance.items():
            if key in props:
                errors.extend(validate_schema(value, props[key], f"{path}.{key}"))
            elif addl is False:
                errors.append(f"{path}: unexpected property '{key}'")
            elif isinstance(addl, Mapping):
                errors.extend(validate_schema(value, addl, f"{path}.{key}"))
    return errors


def load_schema(name: str) -> dict[str, Any]:
    return load_json(SCHEMA_DIR / SCHEMA_FILES[name])


# ---------------------------------------------------------------------------
# colour / accessibility math
# ---------------------------------------------------------------------------

def hex_to_rgb(value: str) -> tuple[int, int, int]:
    if not isinstance(value, str) or not HEX_RE.match(value):
        raise ValueError(f"invalid hex colour: {value!r}")
    v = value.lstrip("#")
    return int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)


def _srgb_channel(c: int) -> float:
    x = c / 255.0
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    r, g, b = hex_to_rgb(hex_color)
    return 0.2126 * _srgb_channel(r) + 0.7152 * _srgb_channel(g) + 0.0722 * _srgb_channel(b)


def contrast_ratio(fg: str, bg: str) -> float:
    l1, l2 = relative_luminance(fg), relative_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def grayscale_hex(hex_color: str) -> str:
    r, g, b = hex_to_rgb(hex_color)
    y = int(round(0.2126 * r + 0.7152 * g + 0.0722 * b))
    return f"#{y:02X}{y:02X}{y:02X}"


def _rgb_to_lab(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    r, g, b = (_srgb_channel(c) for c in rgb)
    # sRGB D65 -> XYZ
    x = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b
    xn, yn, zn = 0.95047, 1.0, 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x / xn), f(y / yn), f(z / zn)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_lstar(a: str, b: str) -> float:
    la = _rgb_to_lab(hex_to_rgb(a))[0]
    lb = _rgb_to_lab(hex_to_rgb(b))[0]
    return abs(la - lb)


def compute_accessibility(style: Mapping[str, Any]) -> dict[str, Any]:
    roles: Mapping[str, str] = style.get("color_roles") or {}
    acc = style.get("accessibility") or {}
    bg = roles.get("background")
    text_roles = list(acc.get("text_roles") or ["neutral"])
    graphical_roles = list(acc.get("graphical_roles") or ["primary_accent", "secondary_accent", "warning"])
    text_min = float(acc.get("text_contrast_min", 4.5))
    graphic_min = float(acc.get("graphic_contrast_min", 3.0))
    gray_min = float(acc.get("grayscale_delta_l_min", 15.0))
    contrast_results: list[dict[str, Any]] = []
    errors: list[str] = []
    warnings: list[str] = []
    if not bg or not HEX_RE.match(str(bg)):
        return {"errors": ["style.color_roles.background is missing or invalid"], "warnings": [],
                "contrast_results": [], "grayscale_results": [], "thresholds": {}}
    for role in text_roles + graphical_roles:
        if role not in roles:
            errors.append(f"accessibility: role '{role}' is not defined in color_roles")
    for role in text_roles:
        if role in roles and isinstance(roles[role], str) and HEX_RE.match(roles[role]):
            ratio = contrast_ratio(roles[role], bg)
            ok = ratio >= text_min
            rec = {"kind": "text", "fg_role": role, "fg": roles[role], "bg_role": "background", "bg": bg,
                   "ratio": round(ratio, 2), "threshold": text_min, "pass": ok}
            contrast_results.append(rec)
            if not ok:
                errors.append(f"accessibility: text role '{role}' contrast {ratio:.2f}:1 < {text_min}:1")
    for role in graphical_roles:
        if role in roles and isinstance(roles[role], str) and HEX_RE.match(roles[role]):
            ratio = contrast_ratio(roles[role], bg)
            ok = ratio >= graphic_min
            rec = {"kind": "graphical", "fg_role": role, "fg": roles[role], "bg_role": "background", "bg": bg,
                   "ratio": round(ratio, 2), "threshold": graphic_min, "pass": ok}
            contrast_results.append(rec)
            if not ok:
                errors.append(f"accessibility: graphical role '{role}' contrast {ratio:.2f}:1 < {graphic_min}:1")
    # Extra explicit pairs, optionally declared in style_tokens.accessibility.extra_pairs
    for pair in acc.get("extra_pairs") or []:
        fg, bgc, kind = pair.get("fg_role"), pair.get("bg_role"), pair.get("kind", "text")
        if fg in roles and bgc in roles:
            ratio = contrast_ratio(roles[fg], roles[bgc])
            threshold = text_min if kind == "text" else graphic_min
            ok = ratio >= threshold
            contrast_results.append({"kind": kind, "fg_role": fg, "fg": roles[fg], "bg_role": bgc, "bg": roles[bgc],
                                     "ratio": round(ratio, 2), "threshold": threshold, "pass": ok})
            if not ok:
                errors.append(f"accessibility: pair {fg} on {bgc} contrast {ratio:.2f}:1 < {threshold}:1")
    gray_roles = list(acc.get("grayscale_roles") or graphical_roles)
    gray_roles = [r for r in gray_roles if r in roles and isinstance(roles[r], str) and HEX_RE.match(roles[r])]
    grayscale_results: list[dict[str, Any]] = []
    for i in range(len(gray_roles)):
        for j in range(i + 1, len(gray_roles)):
            a, b = gray_roles[i], gray_roles[j]
            dl = delta_lstar(roles[a], roles[b])
            ok = dl >= gray_min
            grayscale_results.append({"a_role": a, "b_role": b, "a": roles[a], "b": roles[b],
                                      "a_gray": grayscale_hex(roles[a]), "b_gray": grayscale_hex(roles[b]),
                                      "delta_l": round(dl, 2), "threshold": gray_min, "pass": ok})
            if not ok:
                warnings.append(f"accessibility: grayscale ΔL* between '{a}' and '{b}' is {dl:.1f} < {gray_min:g}")
    palette = []
    for p in style.get("palette") or []:
        if isinstance(p, Mapping) and isinstance(p.get("hex"), str) and HEX_RE.match(p["hex"]):
            palette.append({"name": p.get("name") or p.get("role") or p["hex"], "hex": p["hex"],
                            "gray": grayscale_hex(p["hex"])})
    return {
        "thresholds": {"text_contrast_min": text_min, "graphic_contrast_min": graphic_min,
                       "grayscale_delta_l_min": gray_min},
        "text_roles": text_roles, "graphical_roles": graphical_roles,
        "contrast_results": contrast_results, "grayscale_results": grayscale_results,
        "grayscale_palette": palette,
        "errors": errors, "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# consistency checks
# ---------------------------------------------------------------------------

def _inside(inner: Sequence[float], outer: Sequence[float], tol: float = 0.6) -> bool:
    ix, iy, iw, ih = inner
    ox, oy, ow, oh = outer
    return ix >= ox - tol and iy >= oy - tol and ix + iw <= ox + ow + tol and iy + ih <= oy + oh + tol


def _overlap(a: Sequence[float], b: Sequence[float]) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def validate_contracts(
    style: Mapping[str, Any] | None,
    layout: Mapping[str, Any] | None,
    content: Mapping[str, Any] | None,
    *,
    update_accessibility: bool = False,
    include_manifest: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    schema_errors: dict[str, list[str]] = {}
    objs = {"style": style, "layout": layout, "content": content}
    for name, obj in objs.items():
        if obj is None:
            schema_errors[name] = ["$: missing document"]
            errors.extend(f"schema.{name}: $: missing document")
            continue
        errs = validate_schema(obj, load_schema(name))
        schema_errors[name] = errs
        errors.extend(f"schema.{name}: {e}" for e in errs)
    if include_manifest is not None:
        errs = validate_schema(include_manifest, load_schema("manifest"))
        schema_errors["manifest"] = errs
        errors.extend(f"schema.manifest: {e}" for e in errs)

    style = style if isinstance(style, dict) else {}
    layout = layout if isinstance(layout, dict) else {}
    content = content if isinstance(content, dict) else {}
    capacity_warnings: list[dict[str, Any]] = []

    # ---- style / accessibility
    acc: dict[str, Any] = {}
    roles = style.get("color_roles") if isinstance(style.get("color_roles"), dict) else {}
    for k, v in roles.items():
        if not isinstance(v, str) or not HEX_RE.match(v):
            errors.append(f"style.color_roles.{k}: expected #RRGGBB, got {v!r}")
    if roles:
        acc = compute_accessibility(style)
        errors.extend(acc["errors"])
        warnings.extend(acc["warnings"])
        if update_accessibility:
            a = dict(style.get("accessibility") or {})
            a.update({
                "text_roles": acc.get("text_roles", []),
                "graphical_roles": acc.get("graphical_roles", []),
                "thresholds": acc.get("thresholds", {}),
                "contrast_results": acc.get("contrast_results", []),
                "grayscale_results": acc.get("grayscale_results", []),
                "grayscale_palette": acc.get("grayscale_palette", []),
            })
            style["accessibility"] = a

    # ---- layout references
    canvas = layout.get("canvas") if isinstance(layout.get("canvas"), dict) else {}
    cw, ch = canvas.get("width"), canvas.get("height")
    canvas_bbox = None
    if isinstance(cw, (int, float)) and isinstance(ch, (int, float)):
        canvas_bbox = [0.0, 0.0, float(cw), float(ch)]
    constraints = layout.get("constraints") if isinstance(layout.get("constraints"), dict) else {}
    if canvas_bbox and isinstance(constraints.get("canvas_size"), list) and len(constraints["canvas_size"]) == 2:
        if abs(constraints["canvas_size"][0] - cw) > 0.5 or abs(constraints["canvas_size"][1] - ch) > 0.5:
            errors.append(f"layout.constraints.canvas_size {constraints['canvas_size']} != canvas {(cw, ch)}")
    margin = float(constraints.get("margin", 0) or 0)
    panels = layout.get("panels") if isinstance(layout.get("panels"), list) else []
    slots = layout.get("slots") if isinstance(layout.get("slots"), list) else []
    flow = layout.get("flow") if isinstance(layout.get("flow"), list) else []
    module_list = content.get("modules") if isinstance(content.get("modules"), list) else []
    edge_list = content.get("edges") if isinstance(content.get("edges"), list) else []
    ann_list = content.get("annotations") if isinstance(content.get("annotations"), list) else []
    data_slots = content.get("data_slots") if isinstance(content.get("data_slots"), list) else []

    panel_by_id: dict[str, dict[str, Any]] = {}
    for p in panels:
        if not isinstance(p, dict):
            continue
        pid = p.get("id")
        if pid in panel_by_id:
            errors.append(f"layout.panels: duplicate id '{pid}'")
        panel_by_id[pid] = p
        bb = p.get("bbox")
        if isinstance(bb, list) and len(bb) == 4 and canvas_bbox:
            if not _inside(bb, [margin, margin, cw - 2 * margin, ch - 2 * margin]):
                errors.append(f"layout.panels[{pid}]: bbox {bb} outside canvas margins (margin={margin:g})")
    orders = [p.get("reading_order") for p in panels if isinstance(p, dict)]
    if len(orders) != len(set(orders)):
        warnings.append("layout.panels: reading_order values are not unique")
    slot_by_id: dict[str, dict[str, Any]] = {}
    for s in slots:
        if not isinstance(s, dict):
            continue
        sid = s.get("id")
        if sid in slot_by_id:
            errors.append(f"layout.slots: duplicate id '{sid}'")
        slot_by_id[sid] = s
        bb = s.get("bbox")
        if isinstance(bb, list) and len(bb) == 4 and canvas_bbox:
            if not _inside(bb, canvas_bbox):
                errors.append(f"layout.slots[{sid}]: bbox {bb} outside canvas")
            if isinstance(s.get("aspect"), (int, float)) and bb[3] > 0:
                ar = bb[2] / bb[3]
                if abs(ar - float(s["aspect"])) / float(s["aspect"]) > 0.08:
                    warnings.append(f"layout.slots[{sid}]: aspect {s['aspect']} does not match bbox aspect {ar:.2f}")
        if s.get("panel_id"):
            p = panel_by_id.get(s["panel_id"])
            if p is None:
                errors.append(f"layout.slots[{sid}]: panel_id '{s['panel_id']}' not found")
            elif isinstance(bb, list) and isinstance(p.get("bbox"), list) and not _inside(bb, p["bbox"]):
                errors.append(f"layout.slots[{sid}]: bbox {bb} extends outside panel {s['panel_id']}")
    for f in flow:
        if not isinstance(f, dict):
            continue
        for key in ("from", "to"):
            if f.get(key) not in slot_by_id:
                errors.append(f"layout.flow: {key} references unknown slot '{f.get(key)}'")
    # panel slot capacities
    slots_per_panel: dict[str, int] = {}
    for s in slots:
        if isinstance(s, dict) and s.get("panel_id"):
            slots_per_panel[s["panel_id"]] = slots_per_panel.get(s["panel_id"], 0) + 1
    for pid, count in slots_per_panel.items():
        p = panel_by_id.get(pid)
        if p and isinstance(p.get("capacity"), int) and count > p["capacity"]:
            msg = f"panel '{pid}': {count} slots exceed capacity {p['capacity']}"
            warnings.append(msg)
            capacity_warnings.append({"scope": "panel_slots", "id": pid, "used": count, "capacity": p["capacity"]})

    # ---- content consistency
    module_ids: list[str] = []
    for m in module_list:
        if not isinstance(m, dict):
            continue
        mid = m.get("id")
        if mid in module_ids:
            errors.append(f"content.modules: duplicate id '{mid}'")
        if mid:
            module_ids.append(mid)
        if m.get("slot_id") not in slot_by_id:
            errors.append(f"content.modules[{mid}]: slot_id '{m.get('slot_id')}' not found in layout.slots")
    edge_ids: list[str] = []
    for e in edge_list:
        if not isinstance(e, dict):
            continue
        eid = e.get("id")
        if eid in edge_ids:
            errors.append(f"content.edges: duplicate id '{eid}'")
        edge_ids.append(eid)
        for key in ("from", "to"):
            if e.get(key) not in module_ids:
                errors.append(f"content.edges[{eid}]: {key} references unknown module '{e.get(key)}'")
    for a in ann_list:
        if not isinstance(a, dict):
            continue
        if a.get("slot_id") and a["slot_id"] not in slot_by_id:
            errors.append(f"content.annotations[{a.get('id')}]: slot_id '{a['slot_id']}' not found")
        if isinstance(a.get("bbox"), list) and len(a["bbox"]) == 4 and canvas_bbox and not _inside(a["bbox"], canvas_bbox):
            errors.append(f"content.annotations[{a.get('id')}]: bbox outside canvas")
    for d in data_slots:
        if not isinstance(d, dict):
            continue
        if d.get("slot_id") not in slot_by_id:
            errors.append(f"content.data_slots[{d.get('id')}]: slot_id '{d.get('slot_id')}' not found")
        if d.get("values") and d.get("source", "none") not in ("user_provided", "illustrative"):
            warnings.append(f"content.data_slots[{d.get('id')}]: values present without source=user_provided/illustrative")

    # labels_exact coverage
    texts: list[tuple[str, str]] = []
    for m in module_list:
        if not isinstance(m, dict):
            continue
        texts.append((f"module:{m.get('id')}", str(m.get("label", ""))))
        if m.get("detail"):
            texts.append((f"module:{m.get('id')}.detail", str(m["detail"])))
        for j, it in enumerate(m.get("items") or []):
            texts.append((f"module:{m.get('id')}.items[{j}]", str(it)))
    for e in edge_list:
        if isinstance(e, dict) and e.get("label"):
            texts.append((f"edge:{e.get('id')}", str(e["label"])))
    for a in ann_list:
        if isinstance(a, dict) and a.get("text"):
            texts.append((f"annotation:{a.get('id')}", str(a["text"])))
    for d in data_slots:
        if isinstance(d, dict) and d.get("label"):
            texts.append((f"data_slot:{d.get('id')}", str(d["label"])))
    labels_exact = content.get("labels_exact") if isinstance(content.get("labels_exact"), list) else []
    if len(labels_exact) != len(set(labels_exact)):
        warnings.append("content.labels_exact: contains duplicates")
    all_text = "\n".join(t for _, t in texts)
    for lab in labels_exact:
        if not isinstance(lab, str):
            continue
        if lab not in all_text:
            errors.append(f"content.labels_exact: label {lab!r} does not occur in module/edge/annotation/data text")
    explicit_label_texts = set()
    for m in module_list:
        if isinstance(m, dict) and m.get("label"):
            explicit_label_texts.add(str(m["label"]))
    for e in edge_list:
        if isinstance(e, dict) and e.get("label"):
            explicit_label_texts.add(str(e["label"]))
    for a in ann_list:
        if isinstance(a, dict) and a.get("text"):
            explicit_label_texts.add(str(a["text"]))
    for d in data_slots:
        if isinstance(d, dict) and d.get("label"):
            explicit_label_texts.add(str(d["label"]))
    for lab in sorted(explicit_label_texts):
        if lab not in labels_exact:
            warnings.append(f"content.labels_exact: rendered label {lab!r} is not listed in exact-label manifest")
    if content.get("confirmed_by_user") is not True:
        warnings.append("content.confirmed_by_user is not true; get explicit user confirmation before rendering/finalizing")

    # ---- capacity
    slot_usage: list[dict[str, Any]] = []
    for sid, s in slot_by_id.items():
        mods = [m for m in module_list if isinstance(m, dict) and m.get("slot_id") == sid]
        anns = [a for a in ann_list if isinstance(a, dict) and a.get("slot_id") == sid]
        ds = [d for d in data_slots if isinstance(d, dict) and d.get("slot_id") == sid]
        used_items = len(mods) + len(anns) + len(ds)
        mod_chars = 0
        for m in mods:
            mod_chars += len(str(m.get("label", ""))) + len(str(m.get("detail", ""))) + sum(len(str(x)) for x in (m.get("items") or []))
        mod_chars += sum(len(str(a.get("text", ""))) for a in anns)
        mod_chars += sum(len(str(d.get("label", ""))) for d in ds)
        max_items = int(s.get("max_items", 0) or 0)
        max_chars = s.get("max_chars")
        rec = {"slot_id": sid, "max_items": max_items, "used_items": used_items,
               "max_chars": max_chars, "used_chars": mod_chars}
        slot_usage.append(rec)
        if max_items and used_items > max_items:
            msg = f"slot '{sid}': {used_items} item(s) exceed capacity {max_items}"
            warnings.append(msg)
            capacity_warnings.append({"scope": "slot_items", "id": sid, "used": used_items, "capacity": max_items})
        if isinstance(max_chars, int) and mod_chars > max_chars:
            msg = f"slot '{sid}': {mod_chars} chars exceed capacity {max_chars}"
            warnings.append(msg)
            capacity_warnings.append({"scope": "slot_chars", "id": sid, "used": mod_chars, "capacity": max_chars})
        if s.get("required") and used_items == 0:
            warnings.append(f"slot '{sid}': required but empty")
            capacity_warnings.append({"scope": "required_empty", "id": sid, "used": 0, "capacity": 1})

    # ---- optional variant overlap sanity for shared panel slots (warning only)
    for i, a in enumerate(slots):
        for b in slots[i + 1:]:
            if isinstance(a, dict) and isinstance(b, dict) and a.get("panel_id") == b.get("panel_id"):
                if isinstance(a.get("bbox"), list) and isinstance(b.get("bbox"), list) and _overlap(a["bbox"], b["bbox"]):
                    warnings.append(f"layout.slots: '{a.get('id')}' and '{b.get('id')}' bboxes overlap")

    report = {
        "ok": len(errors) == 0,
        "schema_errors": schema_errors,
        "errors": errors,
        "warnings": warnings,
        "accessibility": acc,
        "capacity": {"slots": slot_usage, "warnings": capacity_warnings},
        "summary": {"errors": len(errors), "warnings": len(warnings)},
    }
    return report


def validate_files(style_path: str | Path, layout_path: str | Path, content_path: str | Path, *,
                   write_accessibility: bool = False, report_path: str | Path | None = None) -> dict[str, Any]:
    style = load_json(style_path)
    layout = load_json(layout_path)
    content = load_json(content_path)
    report = validate_contracts(style, layout, content, update_accessibility=write_accessibility)
    if write_accessibility and report.get("accessibility"):
        from .manifest import save_json
        save_json(style_path, style)
    if report_path:
        from .manifest import save_json
        save_json(report_path, report)
    return report
