# -*- coding: utf-8 -*-
"""figure-kit: shared toolkit for the figure-redraw and figure-compose skills."""
from __future__ import annotations

__version__ = "1.0.0"

from .builder import DrawioBuilder, probe_image  # noqa: F401
from .manifest import (FigureProject, SourceModifiedError, VALID_MODES,  # noqa: F401
                       VALID_STATUSES, load_json, new_manifest, save_json)

__all__ = [
    "__version__",
    "DrawioBuilder",
    "FigureProject",
    "SourceModifiedError",
    "probe_image",
    "VALID_MODES",
    "VALID_STATUSES",
    "load_json",
    "save_json",
]
