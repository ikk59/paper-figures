# -*- coding: utf-8 -*-
"""Visual-QA helpers built on Pillow (crops, side-by-side, grid overlay)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from .manifest import atomic_write_text


def _pil():
    try:
        from PIL import Image, ImageDraw, ImageFont  # type: ignore
        return Image, ImageDraw, ImageFont
    except Exception as exc:  # pragma: no cover
        raise RuntimeError("Pillow is required for visual QA helpers (pip install pillow)") from exc


def _normalize_regions(regions: Sequence[Mapping[str, Any]] | Mapping[str, Any]) -> list[dict[str, Any]]:
    if isinstance(regions, Mapping):
        if "regions" in regions and isinstance(regions["regions"], list):
            raw = regions["regions"]
        elif "boxes" in regions and isinstance(regions["boxes"], list):
            raw = regions["boxes"]
        else:
            raw = [{"id": k, "bbox": v} for k, v in regions.items()]
    else:
        raw = list(regions)
    out = []
    for i, r in enumerate(raw):
        if not isinstance(r, Mapping):
            raise ValueError("Each region must be an object with bbox [x,y,w,h]")
        rid = str(r.get("id") or f"region_{i + 1}")
        bb = r.get("bbox") or r.get("box")
        if bb is None and all(k in r for k in ("x", "y", "w", "h")):
            bb = [r["x"], r["y"], r["w"], r["h"]]
        if not bb or len(bb) != 4:
            raise ValueError(f"Region {rid} needs bbox [x, y, w, h]")
        out.append({"id": rid, "bbox": [float(v) for v in bb], "label": r.get("label")})
    return out


def crop_regions(image_path: str | Path, regions: Any, out_dir: str | Path, *, scale: float = 2.0,
                 prefix: str = "crop") -> list[dict[str, Any]]:
    """Crop a 2x export by page-space rectangles (page px * scale)."""
    Image, _, _ = _pil()
    img = Image.open(image_path).convert("RGB")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    results = []
    for r in _normalize_regions(regions):
        x, y, w, h = r["bbox"]
        box = (max(0, int(round(x * scale))), max(0, int(round(y * scale))),
               min(img.width, int(round((x + w) * scale))), min(img.height, int(round((y + h) * scale))))
        if box[2] <= box[0] or box[3] <= box[1]:
            raise ValueError(f"Crop region {r['id']} is empty/outside image: {box}")
        crop = img.crop(box)
        fname = f"{prefix}_{r['id']}.png"
        dest = out / fname
        crop.save(dest, format="PNG")
        results.append({"id": r["id"], "label": r.get("label"), "bbox": r["bbox"],
                        "pixel_box": list(box), "path": str(dest), "size": [crop.width, crop.height]})
    return results


def _font(size: int):
    _, _, ImageFont = _pil()
    for cand in ("C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                 "/System/Library/Fonts/Supplemental/Arial.ttf"):
        try:
            return ImageFont.truetype(cand, size)
        except Exception:
            continue
    return ImageFont.load_default()


def side_by_side(reference_path: str | Path, redraw_path: str | Path, out_path: str | Path, *,
                 labels: Sequence[str] = ("Reference", "Redraw"), target_height: int = 900,
                 background: str = "#FFFFFF", gap: int = 24, margin: int = 16,
                 label_height: int = 34) -> dict[str, Any]:
    """Make a labeled side-by-side comparison image (same target height, no stretching)."""
    Image, ImageDraw, _ = _pil()
    ref = Image.open(reference_path).convert("RGB")
    red = Image.open(redraw_path).convert("RGB")

    def fit(im):
        w = max(1, int(round(im.width * target_height / im.height)))
        return im.resize((w, target_height), Image.Resampling.LANCZOS)

    a, b = fit(ref), fit(red)
    width = margin * 2 + a.width + gap + b.width
    height = margin * 2 + label_height + target_height
    canvas = Image.new("RGB", (width, height), background)
    draw = ImageDraw.Draw(canvas)
    font = _font(18)
    draw.text((margin, margin), str(labels[0]), fill="#111111", font=font)
    draw.text((margin + a.width + gap, margin), str(labels[1]), fill="#111111", font=font)
    y = margin + label_height
    canvas.paste(a, (margin, y))
    canvas.paste(b, (margin + a.width + gap, y))
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, format="PNG")
    return {"path": str(out), "size": [width, height], "left_size": [a.width, a.height],
            "right_size": [b.width, b.height], "target_height": target_height}


def overlay_grid(image_path: str | Path, out_path: str | Path, *, step: float = 50.0,
                 scale: float = 2.0, background: str | None = None) -> dict[str, Any]:
    """Overlay a page-coordinate grid on a 2x export (for bounding-box debugging)."""
    Image, ImageDraw, _ = _pil()
    base = Image.open(image_path).convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = _font(12)
    px_step = max(1, int(round(step * scale)))
    for x in range(0, base.width, px_step):
        draw.line([(x, 0), (x, base.height)], fill=(0, 90, 160, 95), width=1)
        draw.text((x + 2, 2), f"{int(round(x / scale))}", fill=(0, 60, 120, 220), font=font)
    for y in range(0, base.height, px_step):
        draw.line([(0, y), (base.width, y)], fill=(0, 90, 160, 95), width=1)
        draw.text((2, y + 2), f"{int(round(y / scale))}", fill=(0, 60, 120, 220), font=font)
    out_img = Image.alpha_composite(base, overlay).convert("RGB")
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out_img.save(out, format="PNG")
    return {"path": str(out), "size": [out_img.width, out_img.height], "step": step, "scale": scale}
