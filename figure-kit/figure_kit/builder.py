# -*- coding: utf-8 -*-
"""Draw.io XML builder shared by figure-redraw and figure-compose.

The builder only emits deterministic, self-contained ``.drawio`` XML.  It does
not call the draw.io CLI; see :mod:`figure_kit.export` for rendering.
"""
from __future__ import annotations

import base64
import hashlib
import html as _html
import inspect
import os
import re
import struct
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

SVG_MIME = "image/svg+xml"
MIME_BY_EXT = {
    ".svg": SVG_MIME,
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}

_ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | os.PathLike[str]) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def slugify(value: str, max_len: int = 38) -> str:
    text = re.sub(r"<[^>]+>", " ", str(value or ""))
    text = _html.unescape(text)
    text = re.sub(r"[^A-Za-z0-9]+", "_", text.strip().lower()).strip("_")
    return text[:max_len].rstrip("_") or "item"


def _parse_number(value: str | None) -> float | None:
    if not value:
        return None
    m = re.match(r"\s*([0-9]+(?:\.[0-9]+)?)", str(value))
    return float(m.group(1)) if m else None


def _svg_root_attrs(text: str) -> tuple[dict[str, str], re.Match[str]]:
    m = re.search(r"<svg\b[^>]*>", text, flags=re.IGNORECASE | re.DOTALL)
    if not m:
        raise ValueError("SVG root <svg> element not found")
    attrs: dict[str, str] = {}
    for am in re.finditer(r"([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*([\"'])(.*?)\2", m.group(0), re.DOTALL):
        attrs[am.group(1)] = _html.unescape(am.group(3))
    return attrs, m


def probe_image(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Return basic intrinsic metadata for SVG, PNG or JPEG images."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"Image asset not found: {p}")
    ext = p.suffix.lower()
    mime = MIME_BY_EXT.get(ext)
    if not mime:
        raise ValueError(f"Unsupported image type '{ext}': {p} (supported: SVG, PNG, JPG)")
    data = p.read_bytes()
    if ext == ".svg":
        text = data.decode("utf-8", errors="replace")
        attrs, _ = _svg_root_attrs(text)
        w = _parse_number(attrs.get("width"))
        h = _parse_number(attrs.get("height"))
        vb = attrs.get("viewBox") or attrs.get("viewbox")
        if (w is None or h is None) and vb:
            parts = [float(x) for x in re.split(r"[\s,]+", vb.strip()) if x]
            if len(parts) == 4:
                w, h = parts[2], parts[3]
        if not w or not h:
            raise ValueError(f"Cannot determine SVG size (width/height/viewBox): {p}")
        return {"mime": mime, "type": "svg", "vector": True, "width": float(w), "height": float(h),
                "width_px": int(round(w)), "height_px": int(round(h)), "bytes": len(data), "sha256": sha256_bytes(data)}
    if ext == ".png":
        if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError(f"Invalid PNG header: {p}")
        w, h = struct.unpack(">II", data[16:24])
        return {"mime": mime, "type": "png", "vector": False, "width": float(w), "height": float(h),
                "width_px": int(w), "height_px": int(h), "bytes": len(data), "sha256": sha256_bytes(data)}
    # JPEG: scan markers for a SOF segment.
    if data[:2] != b"\xff\xd8":
        raise ValueError(f"Invalid JPEG header: {p}")
    i = 2
    w = h = None
    while i + 3 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        i += 2
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            continue
        if i + 2 > len(data):
            break
        seg_len = struct.unpack(">H", data[i:i + 2])[0]
        if seg_len < 2 or i + seg_len > len(data):
            break
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if i + 7 > len(data):
                break
            h, w = struct.unpack(">HH", data[i + 3:i + 7])
            break
        i += seg_len
    if not w or not h:
        raise ValueError(f"Cannot read JPEG dimensions: {p}")
    return {"mime": mime, "type": "jpg", "vector": False, "width": float(w), "height": float(h),
            "width_px": int(w), "height_px": int(h), "bytes": len(data), "sha256": sha256_bytes(data)}


def _crop_svg_cover(svg_text: str, slot_w: float, slot_h: float) -> tuple[bytes, tuple[float, float, float, float]]:
    attrs, m = _svg_root_attrs(svg_text)
    vb = attrs.get("viewBox") or attrs.get("viewbox")
    if vb:
        parts = [float(x) for x in re.split(r"[\s,]+", vb.strip()) if x]
        if len(parts) != 4:
            raise ValueError("Invalid SVG viewBox")
        vx, vy, vw, vh = parts
    else:
        w = _parse_number(attrs.get("width")) or 0.0
        h = _parse_number(attrs.get("height")) or 0.0
        vx, vy, vw, vh = 0.0, 0.0, w, h
    if vw <= 0 or vh <= 0:
        raise ValueError("SVG has no usable size for cover crop")
    target_ar = slot_w / slot_h
    source_ar = vw / vh
    if source_ar > target_ar:  # source wider -> crop left/right
        nw = vh * target_ar
        nh = vh
        nx = vx + (vw - nw) / 2.0
        ny = vy
    else:  # source taller/narrower -> crop top/bottom
        nw = vw
        nh = vw / target_ar
        nx = vx
        ny = vy + (vh - nh) / 2.0
    root = m.group(0)
    def set_attr(tag: str, name: str, value: str) -> str:
        pat = re.compile(rf"\b{re.escape(name)}\s*=\s*([\"']).*?\1", re.DOTALL)
        if pat.search(tag):
            return pat.sub(f'{name}="{value}"', tag, count=1)
        return tag[:-1] + f' {name}="{value}">'
    new_root = root
    new_root = set_attr(new_root, "viewBox", f"{nx:.4f} {ny:.4f} {nw:.4f} {nh:.4f}")
    new_root = set_attr(new_root, "width", f"{slot_w * 10:.2f}")
    new_root = set_attr(new_root, "height", f"{slot_h * 10:.2f}")
    new_root = set_attr(new_root, "preserveAspectRatio", "none")
    out = svg_text[:m.start()] + new_root + svg_text[m.end():]
    return out.encode("utf-8"), (nx, ny, nw, nh)


def _crop_raster_cover(path: Path, slot_w: float, slot_h: float) -> tuple[bytes, tuple[float, float]]:
    try:
        from PIL import Image  # type: ignore
    except Exception as exc:  # pragma: no cover - optional dependency
        raise RuntimeError("fit='cover' for PNG/JPG requires Pillow (pip install pillow)") from exc
    with Image.open(path) as im:
        sw, sh = im.size
        target_ar = slot_w / slot_h
        source_ar = sw / sh
        if source_ar > target_ar:
            cw = int(round(sh * target_ar))
            ch = sh
            left = (sw - cw) // 2
            top = 0
        else:
            cw = sw
            ch = int(round(sw / target_ar))
            left = 0
            top = (sh - ch) // 2
        crop = im.crop((left, top, left + cw, top + ch)).convert("RGB")
        import io
        buf = io.BytesIO()
        crop.save(buf, format="PNG")
        return buf.getvalue(), (float(cw), float(ch))


class DrawioBuilder:
    """Small, deterministic draw.io XML builder.

    Parameters mirror common draw.io styles and add a registry of placed
    objects/assets so that a project can write an auditable manifest.
    """

    def __init__(
        self,
        page_width: float,
        page_height: float,
        *,
        diagram_id: str = "figure",
        diagram_name: str = "Figure",
        background: str = "#FFFFFF",
        font_family: str = "Times New Roman",
        assets: Mapping[str, str | os.PathLike[str]] | None = None,
        asset_metadata: Mapping[str, Mapping[str, Any]] | None = None,
        modified: str = "2026-01-01T00:00:00.000Z",
        drawio_version: str = "32.8.0",
    ) -> None:
        self.page_width = float(page_width)
        self.page_height = float(page_height)
        self.diagram_id = diagram_id
        self.diagram_name = diagram_name
        self.background = background
        self.font_family = font_family
        self.assets: dict[str, str | os.PathLike[str]] = dict(assets or {})
        self.asset_metadata: dict[str, Mapping[str, Any]] = dict(asset_metadata or {})
        self.modified = modified
        self.drawio_version = drawio_version

        self.cells: list[str] = []
        self._ids: set[str] = {"0", "1"}
        self._counters: dict[str, int] = defaultdict(int)
        self._scope: list[tuple[str, float, float]] = [("1", 0.0, 0.0)]
        self._base64_cache: dict[str, tuple[str, str]] = {}
        self._objects: list[dict[str, Any]] = []
        self._assets_used: dict[str, dict[str, Any]] = {}
        self._fonts: set[str] = set()
        self._images_in_scopes: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # ids / caller source
    # ------------------------------------------------------------------
    @staticmethod
    def _callsite(steps: int = 2) -> str:
        frame = inspect.currentframe()
        # currentframe is _callsite -> public builder method (1) -> user script (2)
        for _ in range(steps):
            if frame is not None:
                frame = frame.f_back
        if frame is not None:
            return f"{Path(frame.f_code.co_filename).name}:{frame.f_lineno}"
        return "builder"

    @staticmethod
    def _callsite_from(extra: int) -> str:
        # used by edge(): currentframe -> _callsite_from (not counted) -> edge (1) -> user (2)
        return DrawioBuilder._callsite(max(1, extra))

    def _new_id(self, prefix: str, hint: str | None = None, explicit: str | None = None) -> str:
        if explicit is not None:
            cid = str(explicit)
            if not _ID_RE.match(cid):
                raise ValueError(f"Invalid drawio id '{cid}' (use letters, digits, '_', '-', '.')")
            if cid in self._ids:
                raise ValueError(f"Duplicate drawio id: {cid}")
            self._ids.add(cid)
            return cid
        base = prefix if not hint else f"{prefix}_{slugify(hint)}"
        if base not in self._ids:
            self._ids.add(base)
            return base
        i = 2
        while f"{base}_{i}" in self._ids:
            i += 1
        cid = f"{base}_{i}"
        self._ids.add(cid)
        return cid

    # ------------------------------------------------------------------
    # registry helpers
    # ------------------------------------------------------------------
    def _record(self, cid: str, kind: str, bbox: Sequence[float], *, source: str | None = None,
                status: str | None = None, **extra: Any) -> None:
        rec: dict[str, Any] = {
            "id": cid,
            "type": kind,
            "source": source or self._callsite(),
            "bbox": [round(float(v), 3) for v in bbox],
            # Every object carries a data/artifact status; structural objects default to verified.
            "status": status if status is not None else "verified",
        }
        rec.update({k: v for k, v in extra.items() if v is not None})
        self._objects.append(rec)

    @property
    def objects(self) -> list[dict[str, Any]]:
        return [dict(o) for o in self._objects]

    @property
    def fonts(self) -> list[str]:
        return sorted(self._fonts)

    def asset_records(self) -> list[dict[str, Any]]:
        return [dict(v) for _, v in sorted(self._assets_used.items())]

    # ------------------------------------------------------------------
    # low level
    # ------------------------------------------------------------------
    def _emit_vertex(self, cid: str, x: float, y: float, w: float, h: float, style: str, value: str) -> None:
        parent, ox, oy = self._scope[-1]
        lx, ly = float(x) - ox, float(y) - oy
        self.cells.append(
            f'<mxCell id="{_html.escape(cid, quote=True)}" value="{_html.escape(str(value), quote=True)}" '
            f'style="{_html.escape(style, quote=True)}" vertex="1" parent="{_html.escape(parent, quote=True)}">'
            f'<mxGeometry x="{lx:.2f}" y="{ly:.2f}" width="{float(w):.2f}" height="{float(h):.2f}" as="geometry"/>'
            f'</mxCell>'
        )

    def _vertex(self, x: float, y: float, w: float, h: float, style: str, value: str = "",
                cid: str | None = None, *, kind: str = "shape", prefix: str = "shape",
                hint: str | None = None, source: str | None = None, status: str | None = None,
                **extra: Any) -> str:
        cid = self._new_id(prefix, hint, explicit=cid) if cid is not None else self._new_id(prefix, hint)
        self._emit_vertex(cid, x, y, w, h, style, value)
        # _callsite -> _vertex -> public builder method -> user script
        self._record(cid, kind, (x, y, w, h), source=source or self._callsite(3), status=status, **extra)
        return cid

    # ------------------------------------------------------------------
    # native shapes
    # ------------------------------------------------------------------
    def rect(self, x: float, y: float, w: float, h: float, fill: str = "#FFFFFF", stroke: str = "#111111",
             sw: float = 1.5, rounded: bool = False, arc: float = 15, dashed: bool = False,
             dash: str = "5 3", value: str = "", grad: str | None = None, grad_dir: str = "east",
             fs: float = 10, bold: bool = False, italic: bool = False, color: str = "#111111",
             font: str | None = None, align: str = "center", valign: str = "middle", rot: float = 0,
             extra: str = "", *, id: str | None = None, html_value: bool = False,
             status: str | None = None, hint: str | None = None, source: str | None = None,
             kind: str = "shape") -> str:
        font = font or self.font_family
        self._fonts.add(font)
        raw_value = value if html_value else _html.escape(str(value), quote=False)
        st = ["rounded=1" if rounded else "rounded=0", "whiteSpace=wrap", "html=1",
              f"fillColor={fill}", f"strokeColor={stroke}", f"strokeWidth={sw}"]
        if rounded:
            st.append(f"arcSize={arc}")
        if dashed:
            st += ["dashed=1", f"dashPattern={dash}"]
        if grad:
            st += [f"gradientColor={grad}", f"gradientDirection={grad_dir}"]
        if value:
            st += [f"fontFamily={font}", f"fontSize={fs}", f"fontColor={color}",
                   f"align={align}", f"verticalAlign={valign}"]
            if bold:
                st.append("fontStyle=1")
            if italic:
                st.append("fontStyle=3" if bold else "fontStyle=2")
        if rot:
            st.append(f"rotation={rot}")
        if extra:
            st.append(extra)
        return self._vertex(x, y, w, h, ";".join(st) + ";", raw_value, cid=id,
                            kind=kind, prefix="box", hint=hint or (value if value else None),
                            source=source, status=status)

    def ellipse(self, x: float, y: float, w: float, h: float, fill: str = "#FFFFFF", stroke: str = "#111111",
                sw: float = 1.2, value: str = "", fs: float = 9.5, bold: bool = False,
                color: str = "#111111", extra: str = "", *, id: str | None = None, html_value: bool = False,
                status: str | None = None, hint: str | None = None, source: str | None = None,
                kind: str = "shape") -> str:
        self._fonts.add(self.font_family)
        raw_value = value if html_value else _html.escape(str(value), quote=False)
        st = (f"ellipse;whiteSpace=wrap;html=1;aspect=fixed;fillColor={fill};strokeColor={stroke};"
              f"strokeWidth={sw};")
        if value:
            st += (f"fontFamily={self.font_family};fontSize={fs};fontColor={color};"
                   "align=center;verticalAlign=middle;")
            if bold:
                st += "fontStyle=1;"
        if extra:
            st += extra
        return self._vertex(x, y, w, h, st, raw_value, cid=id, kind=kind, prefix="oval",
                            hint=hint or (value if value else None), source=source, status=status)

    def text(self, x: float, y: float, w: float, h: float, value: str, fs: float = 10,
             bold: bool = False, italic: bool = False, color: str = "#111111", align: str = "center",
             valign: str = "middle", rot: float = 0, font: str | None = None,
             lh: float | None = None, extra: str = "", *, html: bool = False, id: str | None = None,
             status: str | None = None, hint: str | None = None, source: str | None = None) -> str:
        """Add a text label.

        By default the value is plain text: ``&``, ``<`` and ``>`` are escaped
        so they render literally.  Pass ``html=True`` only for trusted draw.io
        rich-text markup such as ``<b>``, ``<i>``, ``<sub>`` or ``<br>``.
        """
        font = font or self.font_family
        self._fonts.add(font)
        raw = value if html else _html.escape(str(value), quote=False)
        if lh is not None:
            raw = f'<div style="line-height:{lh}">{raw}</div>'
        st = (f"text;html=1;strokeColor=none;fillColor=none;align={align};verticalAlign={valign};"
              f"whiteSpace=wrap;rounded=0;fontFamily={font};fontSize={fs};fontColor={color};"
              "spacing=0;spacingTop=0;spacingBottom=0;spacingLeft=0;spacingRight=0;")
        if bold:
            st += "fontStyle=1;"
        if italic:
            st += "fontStyle=3;" if bold else "fontStyle=2;"
        if rot:
            st += f"rotation={rot};"
        if extra:
            st += extra
        return self._vertex(x, y, w, h, st, raw, cid=id, kind="text", prefix="lbl",
                            hint=hint or value, source=source, status=status)

    def vtext(self, cx: float, cy: float, length: float, thickness: float, value: str,
              fs: float = 10, **kw: Any) -> str:
        """Rotated (bottom-to-top) text with swapped pre-rotation geometry.

        draw.io rotates around the cell centre.  If a long label is put in a
        narrow unrotated box, wrapping happens before rotation and can push the
        page bounds out.  Swapping width/height *before* setting
        ``rotation=270`` keeps the rotated label inside the page.
        """
        return self.text(cx - length / 2.0, cy - thickness / 2.0, length, thickness, value,
                         fs=fs, rot=270, **kw)

    def rich_text(self, x: float, y: float, w: float, h: float, value_html: str, **kw: Any) -> str:
        return self.text(x, y, w, h, value_html, html=True, **kw)

    # ------------------------------------------------------------------
    # edges
    # ------------------------------------------------------------------
    def edge(self, pts: Sequence[Sequence[float]], color: str = "#111111", sw: float = 1.2,
             end: str = "none", start: str = "none", dashed: bool = False, dash: str = "4 3",
             curved: bool = False, rounded: float = 0, opacity: float | None = None,
             end_size: float = 4, extra: str = "", *, id: str | None = None,
             source: str | None = None, target: str | None = None, value: str = "",
             html_value: bool = False, status: str | None = None, hint: str | None = None) -> str:
        if len(pts) < 2:
            raise ValueError("edge requires at least two points")
        raw_value = value if html_value else _html.escape(str(value), quote=False)
        cid = self._new_id("edge", hint, explicit=id) if id is not None else self._new_id("edge", hint)
        parent, ox, oy = self._scope[-1]
        st = (f"endArrow={end};startArrow={start};html=1;rounded={rounded};curved={1 if curved else 0};"
              f"strokeColor={color};strokeWidth={sw};")
        if end != "none":
            st += f"endFill=1;endSize={end_size};"
        if start != "none":
            st += f"startFill=1;startSize={end_size};"
        if dashed:
            st += f"dashed=1;dashPattern={dash};fixDash=1;"
        if opacity is not None:
            st += f"opacity={opacity};"
        if extra:
            st += extra
        (x1, y1), (x2, y2) = pts[0], pts[-1]
        mid = pts[1:-1]
        attrs = f'id="{_html.escape(cid, quote=True)}" value="{_html.escape(str(raw_value), quote=True)}" ' \
                f'style="{_html.escape(st, quote=True)}" edge="1" parent="{_html.escape(parent, quote=True)}"'
        if source:
            attrs += f' source="{_html.escape(source, quote=True)}"'
        if target:
            attrs += f' target="{_html.escape(target, quote=True)}"'
        arr = ""
        if mid:
            arr = '<Array as="points">' + "".join(
                f'<mxPoint x="{float(px) - ox:.2f}" y="{float(py) - oy:.2f}"/>' for px, py in mid
            ) + "</Array>"
        self.cells.append(
            f"<mxCell {attrs}><mxGeometry relative=\"1\" as=\"geometry\">"
            f'<mxPoint x="{float(x1) - ox:.2f}" y="{float(y1) - oy:.2f}" as="sourcePoint"/>'
            f'<mxPoint x="{float(x2) - ox:.2f}" y="{float(y2) - oy:.2f}" as="targetPoint"/>'
            f"{arr}</mxGeometry></mxCell>"
        )
        xs = [float(p[0]) for p in pts]
        ys = [float(p[1]) for p in pts]
        self._record(cid, "edge", (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)),
                     source=self._callsite(), status=status,
                     edge_source=source, edge_target=target,
                     points=[[round(x, 3), round(y, 3)] for x, y in pts])
        return cid

    def line(self, x1: float, y1: float, x2: float, y2: float, **kw: Any) -> str:
        return self.edge([(x1, y1), (x2, y2)], **kw)

    # ------------------------------------------------------------------
    # images
    # ------------------------------------------------------------------
    def _resolve_asset(self, file: str | os.PathLike[str]) -> tuple[str, Path]:
        key = str(file)
        if key in self.assets:
            return key, Path(self.assets[key])
        return Path(key).name, Path(file)

    def _asset_meta(self, name: str, path: Path, overrides: Mapping[str, Any] | None) -> dict[str, Any]:
        base = dict(self.asset_metadata.get(name, {}))
        if overrides:
            base.update({k: v for k, v in overrides.items() if v is not None})
        base.setdefault("name", name)
        base.setdefault("source", name)
        base.setdefault("mockup", False)
        base.setdefault("user_provided", False)
        base.setdefault("status", None)
        base.setdefault("path", str(path))
        return base

    def _register_asset_use(self, name: str, path: Path, info: dict[str, Any], meta: dict[str, Any],
                            fit: str, required_px: tuple[int, int], actual_px: tuple[int, int] | None,
                            ok: bool, detail: dict[str, Any]) -> None:
        rec = self._assets_used.get(name)
        if rec is None:
            rec = {
                "name": name,
                "path": str(path),
                "file": path.name,
                "type": info["type"],
                "mime": info["mime"],
                "vector": info["vector"],
                "width": info["width_px"],
                "height": info["height_px"],
                "bytes": info["bytes"],
                "sha256": info["sha256"],
                "source": meta.get("source"),
                "mockup": bool(meta.get("mockup")),
                "user_provided": bool(meta.get("user_provided")),
                "status": meta.get("status"),
                "fit_modes": [],
                "uses": 0,
                "min_resolution_ok": True,
                "resolution_checks": [],
            }
            self._assets_used[name] = rec
        if fit not in rec["fit_modes"]:
            rec["fit_modes"].append(fit)
        rec["uses"] += 1
        rec["min_resolution_ok"] = bool(rec["min_resolution_ok"] and ok)
        rec["resolution_checks"].append({
            "fit": fit,
            "required_px": list(required_px),
            "actual_px": list(actual_px) if actual_px else "vector",
            "ok": bool(ok),
            **detail,
        })

    def image(self, x: float, y: float, w: float, h: float, file: str | os.PathLike[str],
              fit: str = "contain", *, name: str | None = None, id: str | None = None,
              source: str | None = None, mockup: bool | None = None,
              user_provided: bool | None = None, status: str | None = None,
              extra: str = "", hint: str | None = None) -> str:
        """Embed an SVG/PNG/JPG asset with ``contain`` or ``cover`` fitting.

        ``contain`` keeps the full image and letterboxes inside the slot.
        ``cover`` center-crops to the slot aspect ratio so photos/portraits are
        never stretched.  Raster resolution is checked against a 2x export of
        the displayed size (vector SVG is treated as resolution-independent).
        """
        if fit not in ("contain", "cover"):
            raise ValueError("fit must be 'contain' or 'cover'")
        callsite = self._callsite()
        resolved_name, path = self._resolve_asset(file)
        name = name or resolved_name
        if not name.endswith(path.suffix):
            name = path.name
        info = probe_image(path)
        meta = self._asset_meta(name, path, {"source": source, "mockup": mockup, "user_provided": user_provided,
                                             "status": status})
        self._fonts.add(self.font_family)
        slot_bbox = [float(x), float(y), float(w), float(h)]
        iw, ih = info["width"], info["height"]
        if fit == "contain":
            slot_ar, img_ar = w / h, iw / ih
            if img_ar >= slot_ar:
                dw, dh = w, w / img_ar
            else:
                dh, dw = h, h * img_ar
            gx, gy = x + (w - dw) / 2.0, y + (h - dh) / 2.0
            required_px = (int(round(dw * 2)), int(round(dh * 2)))
            actual_px = None if info["vector"] else (info["width_px"], info["height_px"])
            ok = True if info["vector"] else (actual_px[0] >= required_px[0] and actual_px[1] >= required_px[1])
            mime = info["mime"]
            b64 = base64.b64encode(path.read_bytes()).decode("ascii")
            des = f"data:{mime},{b64}"
            detail: dict[str, Any] = {}
            if (abs(gx - x) > 0.01 or abs(gy - y) > 0.01 or abs(dw - w) > 0.01 or abs(dh - h) > 0.01):
                detail["contained_box"] = [round(gx, 3), round(gy, 3), round(dw, 3), round(dh, 3)]
        else:
            gx, gy, dw, dh = float(x), float(y), float(w), float(h)
            required_px = (int(round(w * 2)), int(round(h * 2)))
            if info["vector"]:
                svg_text = path.read_text(encoding="utf-8", errors="replace")
                data, crop_box = _crop_svg_cover(svg_text, w, h)
                mime = SVG_MIME
                b64 = base64.b64encode(data).decode("ascii")
                actual_px = None
                ok = True
                detail = {"cover_viewbox": [round(v, 4) for v in crop_box]}
            else:
                data, (cw, ch) = _crop_raster_cover(path, w, h)
                mime = "image/png"
                b64 = base64.b64encode(data).decode("ascii")
                actual_px = (int(round(cw)), int(round(ch)))
                ok = actual_px[0] >= required_px[0] and actual_px[1] >= required_px[1]
                detail = {"cover_crop_px": list(actual_px), "derived_mime": mime}
            # Aspect already matches the slot after cropping.
            detail["cover_stretched"] = False
        self._register_asset_use(name, path, info, meta, fit, required_px, actual_px, ok, detail)
        # Pick a stable object id hint from the asset stem.
        cid = self._new_id("asset", hint or Path(name).stem, explicit=id) if id is not None else \
            self._new_id("asset", hint or Path(name).stem)
        st = (f"shape=image;image=data:{mime},{b64};imageAspect=1;aspect=fixed;"
              "verticalLabelPosition=bottom;verticalAlign=top;html=1;strokeColor=none;fillColor=none;")
        if extra:
            st += extra
        obj_status = status if status is not None else meta.get("status")
        self._emit_vertex(cid, gx, gy, dw, dh, st, "")
        self._record(cid, "image", (gx, gy, dw, dh), source=source or name, status=obj_status,
                     asset=name, asset_file=path.name, asset_sha256=info["sha256"],
                     fit=fit, slot_bbox=slot_bbox, min_resolution_ok=bool(ok),
                     required_px=list(required_px),
                     actual_px=list(actual_px) if actual_px else "vector",
                     defined_at=callsite)
        return cid

    # ------------------------------------------------------------------
    # groups
    # ------------------------------------------------------------------
    @contextmanager
    def group(self, id: str, x: float, y: float, w: float, h: float, *, source: str | None = None,
              status: str | None = None):
        """Create a draw.io group; nested coordinates stay absolute in Python."""
        call_site = source or self._callsite()
        cid = self._new_id("grp", explicit=id)
        parent, ox, oy = self._scope[-1]
        self._emit_vertex(cid, x, y, w, h, "group;", "")
        self._record(cid, "shape", (x, y, w, h), source=call_site, status=status, group=True)
        self._scope.append((cid, float(x), float(y)))
        try:
            yield cid
        finally:
            self._scope.pop()

    # ------------------------------------------------------------------
    # arrow helper (draw.io singleArrow; safe for general use)
    # ------------------------------------------------------------------
    def arrow(self, x: float, y: float, w: float, h: float, direction: str = "east",
              fill: str = "#7FAF5E", grad: str = "#5F8F48", stroke: str = "#4E773D",
              sw: float = 0.7, grad_dir: str | None = None, text: str = "", fs: float = 12,
              bold: bool = True, italic: bool = True, color: str = "#5B1A00", *,
              id: str | None = None, hint: str | None = None) -> str:
        gd = grad_dir or ("east" if direction in ("east", "west") else "south")
        st = (f"shape=singleArrow;direction={direction};whiteSpace=wrap;html=1;fillColor={fill};"
              f"gradientColor={grad};gradientDirection={gd};strokeColor={stroke};strokeWidth={sw};")
        cid = self._vertex(x, y, w, h, st, "", cid=id, kind="shape", prefix="arrow", hint=hint)
        if text:
            if direction == "west":
                tx, tw = x + w * 0.24, w * 0.70
            elif direction == "east":
                tx, tw = x + w * 0.12, w * 0.70
            else:
                tx, tw = x, w
            self.text(tx, y + h * 0.12, tw, h * 0.76, text, fs=fs, bold=bold, italic=italic,
                      color=color, align="center")
        return cid

    # ------------------------------------------------------------------
    # serialization
    # ------------------------------------------------------------------
    def render_xml(self) -> str:
        cells = "\n".join("        " + c for c in self.cells)
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<mxfile host="app.diagrams.net" modified="{_html.escape(self.modified, quote=True)}" '
            f'agent="figure-kit" version="{_html.escape(self.drawio_version, quote=True)}" type="device">\n'
            f'  <diagram id="{_html.escape(self.diagram_id, quote=True)}" name="{_html.escape(self.diagram_name, quote=True)}">\n'
            f'    <mxGraphModel dx="0" dy="0" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" '
            f'arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.page_width:g}" pageHeight="{self.page_height:g}" '
            f'math="0" shadow="0" background="{_html.escape(self.background, quote=True)}">\n'
            '      <root>\n'
            '        <mxCell id="0"/>\n'
            '        <mxCell id="1" parent="0"/>\n'
            f'{cells}\n'
            '      </root>\n'
            '    </mxGraphModel>\n'
            '  </diagram>\n'
            '</mxfile>\n'
        )

    def save(self, path: str | os.PathLike[str]) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.name + ".tmp")
        tmp.write_text(self.render_xml(), encoding="utf-8", newline="\n")
        os.replace(tmp, out)
        return out

    @property
    def embedded_image_count(self) -> int:
        return sum(1 for o in self._objects if o.get("type") == "image")
