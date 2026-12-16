# -*- coding: utf-8 -*-
"""Defaults for structural and mixed diagrams only.

This package intentionally does not provide data-chart styles.
"""
from __future__ import annotations

from typing import Any

PAPER_PRESET: dict[str, Any] = {
    "venue": "paper",
    "font": "Times New Roman",
    "fallback_fonts": ["Arial", "Helvetica", "Symbol"],
    "min_body_label_pt": 7.0,
    "min_subscript_pt": 6.0,
    "key_line_pt_range": [0.5, 1.0],
    "frame_line_pt_range": [0.5, 0.6],
    "max_font_size_levels": 3,
    "text_contrast_min": 4.5,
    "large_text_contrast_min": 3.0,
    "graphic_contrast_min": 3.0,
    "note": "Verify final placed size; venue-specific values stay pending_venue until confirmed.",
}

PRESENTATION_PRESET: dict[str, Any] = {
    "venue": "ppt",
    "font": "Arial",
    "fallback_fonts": ["Helvetica"],
    "canvas_px": [1280, 720],
    "aspect_ratio": "16:9",
    "size_inches": [13.333, 7.5],
    "safe_margin_in": 0.4,
    "safe_margin_px": 38.4,
    "min_label_pt": 12.0,
    "min_body_pt": 14.0,
    "text_contrast_min": 4.5,
    "graphic_contrast_min": 3.0,
    "note": "PPT diagrams are separate files/templates, not a scaled paper figure.",
}

EXPORT_DEFAULTS: dict[str, Any] = {
    "png": {"size": "page", "scale": 2, "embed": True},
    "svg": {"size": "page", "embed_svg_fonts": True, "embed": True},
    "pdf": {"crop": True, "embed": True},
    "image_fit": {"photos": "cover", "icons_formulas": "contain"},
    "min_raster_scale": 2,
}

# Allowed status vocabulary (FR-Q).
ARTIFACT_STATUSES = ("verified", "user_provided", "illustrative", "needs_review", "unverified", "pending_venue")


def get_preset(name: str) -> dict[str, Any]:
    if name == "paper":
        return dict(PAPER_PRESET)
    if name in ("ppt", "presentation"):
        return dict(PRESENTATION_PRESET)
    raise KeyError(f"Unknown diagram preset: {name} (available: paper, ppt)")
