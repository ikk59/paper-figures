# -*- coding: utf-8 -*-
"""Thin wrapper around the vendored figure_kit CLI (self-contained inside the skill)."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from figure_kit.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
