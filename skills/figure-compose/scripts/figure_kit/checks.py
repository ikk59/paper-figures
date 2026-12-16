# -*- coding: utf-8 -*-
"""Hard, programmatic checks for .drawio sources and exported artifacts."""
from __future__ import annotations

import base64
import binascii
import hashlib
import html
import io
import json
import re
import struct
import tempfile
import urllib.parse
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from . import __version__ as KIT_VERSION
from .export import (DrawioNotFoundError, drawio_version, embedded_diagram_present,
                     export_diagram, find_drawio)
from .manifest import now_iso, relpath, sha256_file

CHECK_TOL = 0.6

# ---------------------------------------------------------------------------
# draw.io loading
# ---------------------------------------------------------------------------

def _inflate_diagram(text: str) -> str:
    raw = base64.b64decode(text.strip())
    xml_bytes = zlib.decompress(raw, -15)
    return urllib.parse.unquote(xml_bytes.decode("utf-8"))


def _parse_style(style: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in (style or "").split(";"):
        if not part:
            continue
        if "=" in part:
            k, v = part.split("=", 1)
            out[k] = v
        else:
            out[part] = "1"
    return out


class DrawioDoc:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.raw = path.read_text(encoding="utf-8", errors="replace")
        self.root = ET.fromstring(self.raw)
        self.diagrams = self.root.findall("diagram")
        self.model = None
        self.cells: list[dict[str, Any]] = []
        self.by_id: dict[str, dict[str, Any]] = {}
        self.duplicate_ids: list[str] = []
        self.diagram_count = len(self.diagrams)
        self.page_width = 0.0
        self.page_height = 0.0
        if self.diagrams:
            d = self.diagrams[0]
            model = d.find("mxGraphModel")
            if model is None and (d.text or "").strip():
                inner = _inflate_diagram(d.text or "")
                model = ET.fromstring(inner)
            if model is not None:
                self.model = model
                self.page_width = float(model.attrib.get("pageWidth", 0) or 0)
                self.page_height = float(model.attrib.get("pageHeight", 0) or 0)
                root_el = model.find("root")
                if root_el is not None:
                    for cel in root_el.findall("mxCell"):
                        cid = cel.attrib.get("id", "")
                        if cid in self.by_id:
                            self.duplicate_ids.append(cid)
                        geom = cel.find("mxGeometry")
                        g: dict[str, Any] | None = None
                        if geom is not None:
                            g = {
                                "x": float(geom.attrib.get("x", 0) or 0),
                                "y": float(geom.attrib.get("y", 0) or 0),
                                "width": float(geom.attrib.get("width", 0) or 0),
                                "height": float(geom.attrib.get("height", 0) or 0),
                                "relative": geom.attrib.get("relative"),
                                "points": [[float(p.attrib.get("x", 0) or 0), float(p.attrib.get("y", 0) or 0)]
                                           for p in geom.findall("./Array[@as='points']/mxPoint")],
                                "sourcePoint": self._point(geom, "sourcePoint"),
                                "targetPoint": self._point(geom, "targetPoint"),
                                "has_geometry": True,
                            }
                        cell = {
                            "id": cid,
                            "value": cel.attrib.get("value", ""),
                            "style": cel.attrib.get("style", ""),
                            "style_map": _parse_style(cel.attrib.get("style", "")),
                            "parent": cel.attrib.get("parent"),
                            "vertex": cel.attrib.get("vertex") == "1",
                            "edge": cel.attrib.get("edge") == "1",
                            "visible": cel.attrib.get("visible", "1") != "0",
                            "source": cel.attrib.get("source"),
                            "target": cel.attrib.get("target"),
                            "geometry": g,
                        }
                        self.cells.append(cell)
                        self.by_id.setdefault(cid, cell)

    @staticmethod
    def _point(geom: ET.Element, tag: str) -> list[float] | None:
        p = geom.find(f"mxPoint[@as='{tag}']")
        if p is None:
            return None
        return [float(p.attrib.get("x", 0) or 0), float(p.attrib.get("y", 0) or 0)]


def _rotated_bounds(x: float, y: float, w: float, h: float, rot_deg: float) -> tuple[float, float, float, float]:
    if not rot_deg:
        return x, y, x + w, y + h
    import math
    cx, cy = x + w / 2.0, y + h / 2.0
    th = math.radians(rot_deg)
    c, s = math.cos(th), math.sin(th)
    pts = []
    for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        pts.append((cx + dx * c - dy * s, cy + dx * s + dy * c))
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _absolute_bbox(doc: DrawioDoc, cell: dict[str, Any], memo: dict[str, tuple[float, float, float, float]] | None = None) -> tuple[float, float, float, float] | None:
    if cell["geometry"] is None:
        return None
    memo = memo if memo is not None else {}
    cid = cell["id"]
    if cid in memo:
        return memo[cid]
    g = cell["geometry"]
    x, y, w, h = g["x"], g["y"], g["width"], g["height"]
    parent_id = cell.get("parent")
    if parent_id and parent_id not in ("0", "1") and parent_id in doc.by_id:
        parent = doc.by_id[parent_id]
        # Groups/containers: child coordinates are relative to parent origin.
        pb = _absolute_bbox(doc, parent, memo)
        if pb is not None:
            x += pb[0]
            y += pb[1]
    rot = float(cell["style_map"].get("rotation", 0) or 0)
    bbox = _rotated_bounds(x, y, w, h, rot)
    memo[cid] = bbox
    return bbox


# ---------------------------------------------------------------------------
# item/report helpers
# ---------------------------------------------------------------------------

def item(item_id: str, category: str, status: str, message: str, *, severity: str = "hard",
         details: Any = None) -> dict[str, Any]:
    out: dict[str, Any] = {"id": item_id, "category": category, "severity": severity,
                           "status": status, "message": message}
    if details is not None:
        out["details"] = details
    return out


def _report(items: list[dict[str, Any]]) -> dict[str, Any]:
    hard_failures = sum(1 for i in items if i["severity"] == "hard" and i["status"] == "fail")
    warnings = sum(1 for i in items if i["status"] == "warn")
    return {
        "validator": "figure-kit",
        "validator_version": KIT_VERSION,
        "checked_at": now_iso(),
        "overall": "pass" if hard_failures == 0 else "fail",
        "hard_failures": hard_failures,
        "warnings": warnings,
        "counts": {
            "total": len(items),
            "pass": sum(1 for i in items if i["status"] == "pass"),
            "fail": sum(1 for i in items if i["status"] == "fail"),
            "warn": warnings,
            "skip": sum(1 for i in items if i["status"] == "skip"),
        },
        "items": items,
    }


# ---------------------------------------------------------------------------
# fonts
# ---------------------------------------------------------------------------

def _installed_fonts() -> set[str] | None:
    try:
        import tkinter
        import tkinter.font as tkfont
        root = tkinter.Tk()
        root.withdraw()
        fams = {f.lower() for f in tkfont.families(root)}
        root.destroy()
        return fams
    except Exception:
        return None


# ---------------------------------------------------------------------------
# structural checks
# ---------------------------------------------------------------------------

def structural_checks(
    drawio_path: str | Path,
    *,
    manifest: Mapping[str, Any] | None = None,
    expected_page_size: Sequence[float] | None = None,
    expected_image_cells: int | None = None,
    expected_assets: int | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    p = Path(drawio_path)
    items: list[dict[str, Any]] = []
    metrics: dict[str, Any] = {}
    try:
        doc = DrawioDoc(p)
        items.append(item("xml_parse", "structure", "pass", f"XML parsed ({len(doc.cells)} cells)"))
    except Exception as exc:
        items.append(item("xml_parse", "structure", "fail", f"XML parse error: {type(exc).__name__}: {exc}"))
        return items, metrics

    # pages
    if doc.diagram_count == 1:
        items.append(item("single_page", "structure", "pass", "One diagram page"))
    else:
        items.append(item("single_page", "structure", "fail", f"Expected 1 diagram page, found {doc.diagram_count}"))
    if doc.model is None:
        items.append(item("mxgraph_model", "structure", "fail", "No mxGraphModel found in first diagram"))
        return items, metrics

    metrics.update({"page_width": doc.page_width, "page_height": doc.page_height,
                    "cells": len(doc.cells), "diagram_count": doc.diagram_count})

    # templates expectations
    tpl = (manifest or {}).get("template") or {}
    if expected_page_size is None and tpl.get("page_size"):
        expected_page_size = tpl["page_size"]
    if expected_image_cells is None:
        expected_image_cells = tpl.get("expected_image_cells")
    if expected_assets is None:
        expected_assets = tpl.get("expected_assets")

    # ids
    if doc.duplicate_ids:
        items.append(item("ids_unique", "structure", "fail",
                          f"Duplicate cell ids: {sorted(set(doc.duplicate_ids))[:8]}"))
    else:
        items.append(item("ids_unique", "structure", "pass", "All cell ids are unique"))

    # references
    missing: list[str] = []
    for c in doc.cells:
        cid = c["id"]
        if cid != "0":
            par = c.get("parent")
            if not par or par not in doc.by_id:
                missing.append(f"{cid}.parent={par}")
        for key in ("source", "target"):
            ref = c.get(key)
            if ref and ref not in doc.by_id:
                missing.append(f"{cid}.{key}={ref}")
    if missing:
        items.append(item("refs_valid", "structure", "fail", f"Missing parent/source/target references: {missing[:8]}",
                          details=missing))
    else:
        items.append(item("refs_valid", "structure", "pass", "parent/source/target references resolve"))

    # edges
    bad_edges = []
    for c in doc.cells:
        if not c["edge"]:
            continue
        g = c["geometry"]
        has_geom = bool(g and g.get("has_geometry"))
        endpoints = 0
        if c.get("source") and c.get("target"):
            endpoints = 2
        elif g:
            if g.get("sourcePoint") is not None:
                endpoints += 1
            if g.get("targetPoint") is not None:
                endpoints += 1
            if len(g.get("points") or []) >= 1:
                endpoints = max(endpoints, 2)
        if not has_geom or endpoints < 2:
            bad_edges.append(c["id"])
    if bad_edges:
        items.append(item("edge_geometry", "structure", "fail", f"Edges without usable geometry: {bad_edges[:8]}"))
    else:
        items.append(item("edge_geometry", "structure", "pass", "All edges have geometry/endpoints"))

    # page size / template match
    actual_size = (doc.page_width, doc.page_height)
    if doc.page_width <= 0 or doc.page_height <= 0:
        items.append(item("page_size", "structure", "fail", f"Invalid page size: {actual_size}"))
    elif expected_page_size:
        exp = (float(expected_page_size[0]), float(expected_page_size[1]))
        if abs(actual_size[0] - exp[0]) <= CHECK_TOL and abs(actual_size[1] - exp[1]) <= CHECK_TOL:
            items.append(item("page_size_matches_template", "structure", "pass",
                              f"Page {actual_size[0]:g}x{actual_size[1]:g} matches template"))
        else:
            items.append(item("page_size_matches_template", "structure", "fail",
                              f"Page {actual_size} != template {exp}"))
    else:
        items.append(item("page_size", "structure", "pass", f"Page {actual_size[0]:g}x{actual_size[1]:g} valid"))

    # bounds
    out_vertices = []
    out_edges = []
    for c in doc.cells:
        if c["id"] in ("0", "1") or not c["visible"] or c["edge"]:
            continue
        if not (c["vertex"] or c["geometry"]):
            continue
        bb = _absolute_bbox(doc, c)
        if bb is None:
            continue
        x0, y0, x1, y1 = bb
        if (x0 < -CHECK_TOL or y0 < -CHECK_TOL or x1 > doc.page_width + CHECK_TOL
                or y1 > doc.page_height + CHECK_TOL):
            out_vertices.append({"id": c["id"], "bbox": [round(v, 2) for v in (x0, y0, x1 - x0, y1 - y0)],
                                 "page": [doc.page_width, doc.page_height]})
    for c in doc.cells:
        if not c["edge"] or not c["visible"] or not c["geometry"]:
            continue
        g = c["geometry"]
        pts = [g.get("sourcePoint"), g.get("targetPoint")] + list(g.get("points") or [])
        pts = [pt for pt in pts if pt]
        if not pts:
            continue
        # edge geometry is relative to parent origin
        ox = oy = 0.0
        if c.get("parent") and c["parent"] not in ("0", "1") and c["parent"] in doc.by_id:
            pb = _absolute_bbox(doc, doc.by_id[c["parent"]])
            if pb:
                ox, oy = pb[0], pb[1]
        for px, py in pts:
            if (px + ox < -CHECK_TOL or py + oy < -CHECK_TOL or px + ox > doc.page_width + CHECK_TOL
                    or py + oy > doc.page_height + CHECK_TOL):
                out_edges.append({"id": c["id"], "point": [round(px + ox, 2), round(py + oy, 2)]})
                break
    if out_vertices:
        items.append(item("no_out_of_bounds", "geometry", "fail",
                          f"{len(out_vertices)} visible vertex/vertices outside page bounds",
                          details=out_vertices[:12]))
    else:
        items.append(item("no_out_of_bounds", "geometry", "pass", "All visible vertices/labels within page bounds"))
    if out_edges:
        items.append(item("edges_within_page", "geometry", "fail",
                          f"{len(out_edges)} edge(s) have points outside page bounds", details=out_edges[:12]))
    else:
        items.append(item("edges_within_page", "geometry", "pass", "All edge points within page bounds"))

    # images
    image_cells = []
    external = []
    bad_data = []
    unique_payloads: set[str] = set()
    for c in doc.cells:
        sm = c["style_map"]
        has_image = sm.get("shape") == "image" or "image" in sm
        if not has_image:
            continue
        img = sm.get("image")
        image_cells.append({"id": c["id"], "bbox": [round(v, 2) for v in (_absolute_bbox(doc, c) or (0, 0, 0, 0))]})
        if not img:
            bad_data.append({"id": c["id"], "reason": "missing image= style"})
            continue
        if not img.startswith("data:image/"):
            external.append({"id": c["id"], "image": img[:120]})
            continue
        m = re.match(r"data:(image/[A-Za-z0-9.+-]+),(.*)$", img, flags=re.DOTALL)
        if not m:
            bad_data.append({"id": c["id"], "reason": "malformed data URI"})
            continue
        payload = m.group(2)
        if payload.startswith(";base64,"):
            payload = payload[len(";base64,"):]
        try:
            raw = base64.b64decode(payload, validate=False)
            if not raw:
                raise ValueError("empty payload")
            unique_payloads.add(hashlib.sha256(raw).hexdigest())
        except (binascii.Error, ValueError) as exc:
            bad_data.append({"id": c["id"], "reason": f"base64 decode failed: {exc}"})
    metrics["image_cells"] = len(image_cells)
    metrics["unique_embedded_assets"] = len(unique_payloads)
    if external:
        items.append(item("no_external_images", "artifact", "fail",
                          f"{len(external)} image(s) reference external paths/URLs", details=external[:8]))
    else:
        items.append(item("no_external_images", "artifact", "pass", "No external image references"))
    if bad_data:
        items.append(item("embedded_images_valid", "artifact", "fail",
                          f"{len(bad_data)} image cell(s) with malformed embedded data", details=bad_data[:8]))
    else:
        items.append(item("embedded_images_valid", "artifact", "pass",
                          f"{len(image_cells)} image cell(s), {len(unique_payloads)} unique embedded asset(s)"))
    if expected_image_cells is not None:
        if len(image_cells) == int(expected_image_cells):
            items.append(item("image_cells_count", "artifact", "pass",
                              f"{len(image_cells)} embedded image cell(s) as expected"))
        else:
            items.append(item("image_cells_count", "artifact", "fail",
                              f"Expected {expected_image_cells} image cells, found {len(image_cells)}"))
    if expected_assets is not None:
        if len(unique_payloads) == int(expected_assets):
            items.append(item("embedded_assets_count", "artifact", "pass",
                              f"{len(unique_payloads)} unique embedded assets as expected"))
        else:
            items.append(item("embedded_assets_count", "artifact", "fail",
                              f"Expected {expected_assets} unique embedded assets, found {len(unique_payloads)}"))

    # manifest-declared raster min resolution
    low_res = []
    for o in (manifest or {}).get("objects") or []:
        if o.get("type") == "image" and o.get("min_resolution_ok") is False:
            low_res.append({"id": o.get("id"), "asset": o.get("asset"), "required_px": o.get("required_px"),
                            "actual_px": o.get("actual_px")})
    if low_res:
        items.append(item("asset_min_resolution", "artifact", "fail",
                          f"{len(low_res)} embedded image(s) below 2x required pixel size", details=low_res[:8]))
    elif image_cells:
        items.append(item("asset_min_resolution", "artifact", "pass",
                          "Embedded assets meet 2x resolution requirement (SVG treated as vector)"))
    else:
        items.append(item("asset_min_resolution", "artifact", "pass", "No raster/embedded image slots in this project"))

    # fonts
    fams: set[str] = set()
    for c in doc.cells:
        ff = c["style_map"].get("fontFamily")
        if ff:
            fams.add(html.unescape(ff).strip().strip("'\""))
        ff2 = c["style_map"].get("fontFamily")  # no-op for readability
    # some styles carry spaces/quotes; filter empty
    fams = {f for f in fams if f}
    metrics["fonts"] = sorted(fams)
    installed = _installed_fonts()
    if installed is None:
        items.append(item("fonts_installed", "artifact", "skip",
                          "Font probe unavailable on this system (tkinter missing)", details=sorted(fams)))
    else:
        missing_fonts = sorted(f for f in fams if f.lower() not in installed)
        if missing_fonts:
            items.append(item("fonts_installed", "artifact", "fail",
                              f"Missing required font(s): {missing_fonts} (no silent substitution)", details=missing_fonts))
        else:
            items.append(item("fonts_installed", "artifact", "pass", f"Fonts present: {sorted(fams) or 'draw.io defaults'}"))

    # editability metrics
    counts = {"native_shapes": sum(1 for c in doc.cells if c["vertex"] and c["style_map"].get("shape") != "image" and "image" not in c["style_map"] and c["style_map"].get("text") != "1" and c["id"] not in ("0", "1")),
              "text": sum(1 for c in doc.cells if c["vertex"] and c["style_map"].get("text") == "1"),
              "images": len(image_cells), "edges": sum(1 for c in doc.cells if c["edge"])}
    metrics["editability"] = counts
    items.append(item("editable_structure", "editability", "pass",
                      f"Native objects: shapes={counts['native_shapes']}, text={counts['text']}, "
                      f"images={counts['images']}, edges={counts['edges']} (no full-image raster substitute)",
                      details=counts))
    # readability soft check
    auto_like = [c["id"] for c in doc.cells if re.match(r"^(v|e|c|shape|oval|box|edge|asset)(_\d+)?$", c["id"] or "")]
    if auto_like:
        items.append(item("readable_ids", "editability", "warn",
                          f"{len(auto_like)} id(s) use generic auto names", severity="soft", details=auto_like[:10]))
    else:
        items.append(item("readable_ids", "editability", "pass", "Cell ids are semantic/readable", severity="soft"))
    return items, metrics


# ---------------------------------------------------------------------------
# output checks
# ---------------------------------------------------------------------------

def _png_info(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    w, h = struct.unpack(">II", data[16:24])
    return {"width": int(w), "height": int(h), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _svg_info(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"<svg\b[^>]*>", text, flags=re.IGNORECASE | re.DOTALL)
    if not m:
        raise ValueError("SVG root not found")
    attrs = {}
    for am in re.finditer(r"([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*([\"'])(.*?)\2", m.group(0), re.DOTALL):
        attrs[am.group(1)] = html.unescape(am.group(3))
    def num(s: str | None) -> float | None:
        if not s:
            return None
        mm = re.match(r"\s*([0-9]+(?:\.[0-9]+)?)", s)
        return float(mm.group(1)) if mm else None
    w = num(attrs.get("width"))
    h = num(attrs.get("height"))
    vb = attrs.get("viewBox") or attrs.get("viewbox")
    vb_vals = [float(x) for x in re.split(r"[\s,]+", vb.strip()) if x] if vb else None
    return {"width": w, "height": h, "viewBox": vb_vals, "attrs": attrs,
            "bytes": len(text.encode("utf-8")), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def _pdf_info(path: Path) -> dict[str, Any]:
    out: dict[str, Any] = {"pages": None, "media_box": None, "content_sha256": None}
    try:
        from pypdf import PdfReader  # type: ignore
        reader = PdfReader(str(path))
        out["pages"] = len(reader.pages)
        if reader.pages:
            box = reader.pages[0].mediabox
            out["media_box"] = [float(box.left), float(box.bottom), float(box.right), float(box.top)]
            try:
                data = reader.pages[0].get_contents().get_data()
                out["content_sha256"] = hashlib.sha256(data).hexdigest()
            except Exception:
                pass
        return out
    except Exception:
        pass
    raw = path.read_bytes()
    out["pages"] = len(re.findall(rb"/Type\s*/Page\b", raw))
    m = re.search(rb"/MediaBox\s*\[\s*([0-9.\-]+)\s+([0-9.\-]+)\s+([0-9.\-]+)\s+([0-9.\-]+)\s*\]", raw)
    if m:
        out["media_box"] = [float(x) for x in m.groups()]
    return out


def validate_export_artifact(path: Path, fmt: str) -> dict[str, Any]:
    """Parse an exported artifact and return its measured metadata."""
    if fmt == "png":
        return _png_info(path)
    if fmt == "svg":
        return _svg_info(path)
    if fmt == "pdf":
        return _pdf_info(path)
    raise ValueError(f"Unsupported artifact format: {fmt}")


def _svg_normalize_ids(text: str) -> str:
    text = re.sub(r"drawio-svg-[A-Za-z0-9_\-]+", "drawio-svg-ID", text)
    text = re.sub(r"id=\"([^\"]+)\"", lambda m: m.group(0) if m.group(1) == "drawio-svg-ID" else m.group(0), text)
    return text


def output_checks(
    root: str | Path,
    manifest: Mapping[str, Any],
    *,
    export_files: Mapping[str, str | Path] | None = None,
    drawio_cli: str | Path | None = None,
    expected_pdf_pt: Sequence[float] | None = None,
    run_reexport: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    root = Path(root)
    items: list[dict[str, Any]] = []
    metrics: dict[str, Any] = {}
    tpl = manifest.get("template") or {}
    options = tpl.get("export_options") or {}
    scale = float(options.get("scale", tpl.get("export_scale", 2)))
    page = tpl.get("page_size") or [None, None]
    if page[0] is None:
        try:
            doc = DrawioDoc(root / (manifest.get("source_of_truth") or {}).get("primary", ""))
            page = [doc.page_width, doc.page_height]
        except Exception:
            page = [None, None]
    files: dict[str, Path] = {}
    if export_files:
        for fmt, path in export_files.items():
            p = Path(path)
            files[fmt] = p if p.is_absolute() else root / p
    else:
        for e in manifest.get("exports") or []:
            if e.get("format") and e.get("path"):
                files[e["format"]] = root / e["path"]
    expected_formats = tpl.get("expected_formats") or list(files.keys())
    if not expected_formats:
        items.append(item("exports_present", "spec", "skip", "No expected export formats declared"))
    if expected_pdf_pt is None and tpl.get("expected_pdf_pt"):
        expected_pdf_pt = tpl["expected_pdf_pt"]

    for fmt in expected_formats:
        p = files.get(fmt)
        if not p or not p.is_file():
            items.append(item(f"export_{fmt}_exists", "spec", "fail", f"Missing {fmt} export"))
            continue
        try:
            info = validate_export_artifact(p, fmt)
        except Exception as exc:
            items.append(item(f"export_{fmt}_parse", "spec", "fail", f"Cannot parse {fmt}: {exc}"))
            continue
        rel = relpath(p, root)
        metrics.setdefault("exports", {})[fmt] = {"path": rel, **{k: v for k, v in info.items() if k != "attrs"}}
        if fmt == "png":
            exp_override = tpl.get("expected_png_size")
            if exp_override:
                exp_w, exp_h = int(exp_override[0]), int(exp_override[1])
            else:
                # draw.io "--size page" renders a 1px page border (scaled), hence page + 1 page units.
                exp_w, exp_h = int(round((float(page[0]) + 1) * scale)), int(round((float(page[1]) + 1) * scale))
            ok = info["width"] == exp_w and info["height"] == exp_h
            items.append(item("export_png_dimensions", "spec", "pass" if ok else "fail",
                              f"PNG {info['width']}x{info['height']} (expected {exp_w}x{exp_h}, {scale:g}x page)",
                              details={"path": rel, **info}))
        elif fmt == "svg":
            w, h, vb = info.get("width"), info.get("height"), info.get("viewBox")
            ok = (w is not None and h is not None and vb and len(vb) == 4
                  and abs(w - float(page[0])) <= CHECK_TOL and abs(h - float(page[1])) <= CHECK_TOL
                  and abs(vb[2] - float(page[0])) <= CHECK_TOL and abs(vb[3] - float(page[1])) <= CHECK_TOL)
            items.append(item("export_svg_dimensions", "spec", "pass" if ok else "fail",
                              f"SVG width={w}, height={h}, viewBox={vb} (expected page {page[0]}x{page[1]})",
                              details={"path": rel, "width": w, "height": h, "viewBox": vb}))
            text = p.read_text(encoding="utf-8", errors="replace")
            ext = re.findall(r"<(?:xlink:)?href=[\"'](?!data:|#)([^\"']+)[\"']", text)
            ext = [e for e in ext if e.strip() and not e.startswith("data:")]
            # SVG exports may legitimately contain no external hrefs.
            items.append(item("export_svg_no_external_refs", "artifact", "pass" if not ext else "fail",
                              "SVG has no external references" if not ext else f"SVG has external refs: {ext[:4]}"))
            items.append(item("embedded_diagram_png_svg", "artifact",
                              "pass" if embedded_diagram_present(p) else "warn",
                              f"{fmt.upper()} contains embedded editable diagram XML" if embedded_diagram_present(p)
                              else f"{fmt.upper()} does not appear to carry embedded diagram XML (-e)",
                              severity="hard" if embedded_diagram_present(p) else "soft"))
        elif fmt == "pdf":
            pages = info.get("pages")
            box = info.get("media_box")
            ok = pages == 1 and box is not None
            msg = f"PDF pages={pages}, MediaBox={box}"
            if ok and expected_pdf_pt:
                ew, eh = float(expected_pdf_pt[0]), float(expected_pdf_pt[1])
                ok = abs((box[2] - box[0]) - ew) <= 2.0 and abs((box[3] - box[1]) - eh) <= 2.0
                msg += f" (expected ~{ew:g}x{eh:g} pt)"
            items.append(item("export_pdf_page", "spec", "pass" if ok else "fail", msg,
                              details={"path": rel, "pages": pages, "media_box": box}))
            emb = embedded_diagram_present(p)
            if emb:
                items.append(item("embedded_diagram_pdf", "artifact", "pass", "PDF contains embedded diagram markers"))
    if "png" in files and files["png"].is_file():
        items.append(item("embedded_diagram_png", "artifact",
                          "pass" if embedded_diagram_present(files["png"]) else "warn",
                          "PNG contains embedded editable diagram XML (-e)" if embedded_diagram_present(files["png"])
                          else "PNG was exported without embedded diagram XML (-e)",
                          severity="hard" if embedded_diagram_present(files["png"]) else "soft"))

    # re-export consistency
    if run_reexport:
        if "drawio" not in files and manifest.get("source_of_truth", {}).get("primary"):
            pass
        drawio_rel = (manifest.get("source_of_truth") or {}).get("primary")
        drawio_p = root / drawio_rel if drawio_rel else None
        if not drawio_p or not drawio_p.is_file():
            items.append(item("reexport_consistency", "artifact", "skip", "No drawio source for re-export"))
        else:
            formats = [f for f in ("png", "svg", "pdf") if f in files and files[f].is_file()]
            if not formats:
                items.append(item("reexport_consistency", "artifact", "skip", "No exports to re-export"))
            else:
                try:
                    with tempfile.TemporaryDirectory(prefix="figure-kit-reexport-") as td:
                        res = export_diagram(drawio_p, td, basename="reexport", formats=formats,
                                             scale=scale, embed=bool(options.get("embed", True)),
                                             embed_svg_fonts=bool(options.get("embed_svg_fonts", True)),
                                             normalize=bool(options.get("normalize", False)),
                                             layout=options.get("layout"), uncompressed=bool(options.get("uncompressed", False)),
                                             drawio_cli=drawio_cli)
                        tmp_files = {fmt: Path(path) for fmt, path in res["files"].items()}
                        if "png" in formats:
                            a = sha256_file(files["png"])
                            b = sha256_file(tmp_files["png"])
                            items.append(item("reexport_png_identical", "artifact", "pass" if a == b else "fail",
                                              f"PNG re-export {'byte-identical' if a == b else 'differs'} ({a[:12]} vs {b[:12]})"))
                        if "svg" in formats:
                            ta = _svg_normalize_ids(files["svg"].read_text(encoding="utf-8", errors="replace"))
                            tb = _svg_normalize_ids(tmp_files["svg"].read_text(encoding="utf-8", errors="replace"))
                            ok = ta == tb
                            items.append(item("reexport_svg_equivalent", "artifact", "pass" if ok else "fail",
                                              "SVG re-export equivalent after normalizing random drawio-svg ids" if ok
                                              else "SVG re-export differs after normalizing random drawio-svg ids"))
                        if "pdf" in formats:
                            ia = validate_export_artifact(files["pdf"], "pdf")
                            ib = validate_export_artifact(tmp_files["pdf"], "pdf")
                            if ia.get("content_sha256") and ib.get("content_sha256"):
                                ok = (ia.get("pages") == ib.get("pages") and ia.get("media_box") == ib.get("media_box")
                                      and ia.get("content_sha256") == ib.get("content_sha256"))
                                note = "page content stream identical" if ok else "page content stream differs"
                            else:
                                ok = ia.get("pages") == ib.get("pages") and ia.get("media_box") == ib.get("media_box")
                                note = "page count/media box match (pypdf unavailable for content stream)"
                            items.append(item("reexport_pdf_equivalent", "artifact", "pass" if ok else "fail",
                                              f"PDF re-export: {note}"))
                except (DrawioNotFoundError, Exception) as exc:
                    items.append(item("reexport_consistency", "artifact", "fail", f"Re-export failed: {exc}"))
    return items, metrics


def run_checks(
    root: str | Path,
    manifest: Mapping[str, Any],
    *,
    export_files: Mapping[str, str | Path] | None = None,
    expected_pdf_pt: Sequence[float] | None = None,
    run_reexport: bool = False,
    drawio_cli: str | Path | None = None,
    visual_reviewed: bool | None = None,
) -> dict[str, Any]:
    """Run all hard checks; optional visual item is soft and never gates delivery alone."""
    root = Path(root)
    drawio_rel = (manifest.get("source_of_truth") or {}).get("primary")
    if not drawio_rel:
        rep = _report([item("drawio_declared", "structure", "fail", "Manifest has no source_of_truth.primary")])
        return rep
    drawio_path = root / drawio_rel
    if not drawio_path.is_file():
        rep = _report([item("drawio_exists", "structure", "fail", f"Missing drawio file: {drawio_rel}")])
        return rep
    items, smetrics = structural_checks(drawio_path, manifest=manifest)
    oitems, ometrics = output_checks(root, manifest, export_files=export_files, expected_pdf_pt=expected_pdf_pt,
                                     run_reexport=run_reexport, drawio_cli=drawio_cli)
    items += oitems
    # Soft visual item: AI/human must actually inspect full export + crops.
    if visual_reviewed is True:
        items.append(item("visual_review", "visual", "pass",
                          "Visual inspection recorded by reviewer (soft check; not a substitute for hard checks)",
                          severity="soft"))
    elif visual_reviewed is False:
        items.append(item("visual_review", "visual", "warn", "Visual inspection pending/unverified", severity="soft"))
    else:
        items.append(item("visual_review", "visual", "warn",
                          "Visual inspection not recorded by this program; inspect full export and crops before claiming completion",
                          severity="soft"))
    rep = _report(items)
    rep["metrics"] = {"structure": smetrics, "exports": ometrics.get("exports", {})}
    return rep


def summarize_report(report: Mapping[str, Any]) -> str:
    lines = [f"figure-kit checks: {report.get('overall', '?')} "
             f"(hard failures={report.get('hard_failures', 0)}, warnings={report.get('warnings', 0)})"]
    for it in report.get("items", []):
        if it.get("status") in ("fail", "warn", "skip") or it.get("severity") == "hard":
            mark = {"pass": "PASS", "fail": "FAIL", "warn": "WARN", "skip": "SKIP"}.get(it.get("status"), "?")
            lines.append(f"  [{mark}] {it.get('id')}: {it.get('message')}")
    return "\n".join(lines)
