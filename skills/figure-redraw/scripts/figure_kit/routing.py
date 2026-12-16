# -*- coding: utf-8 -*-
"""Small orthogonal routing helper for template-transfer diagrams (not a layout engine)."""
from __future__ import annotations

from typing import Iterable, Sequence


def _intersects(a: Sequence[float], b: Sequence[float], pad: float = 0.0) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw + pad and bx < ax + aw + pad and ay < by + bh + pad and by < ay + ah + pad


def _center(b: Sequence[float]) -> tuple[float, float]:
    return b[0] + b[2] / 2.0, b[1] + b[3] / 2.0


def route_slots(
    source: Sequence[float],
    target: Sequence[float],
    obstacles: Iterable[Sequence[float]] = (),
    *,
    pad: float = 10.0,
    canvas: Sequence[float] | None = None,
) -> list[tuple[float, float]]:
    """Return an orthogonal polyline from source edge to target edge.

    Only handles the common relative placements used by figure-compose
    skeletons; when a straight fan-out would cross another slot, it detours
    through a corridor beside the stacked slots.  It is deliberately small:
    it is not a general graph layout/obstacle-avoidance engine.
    """
    ax, ay, aw, ah = (float(v) for v in source)
    bx, by, bw, bh = (float(v) for v in target)
    acx, acy = _center(source)
    bcx, bcy = _center(target)
    obs = [tuple(float(v) for v in o) for o in obstacles]
    cw, ch = (float(canvas[0]), float(canvas[1])) if canvas else (1e9, 1e9)

    # Prefer a clear horizontal gutter whenever target is wholly to the side.
    if bx >= ax + aw - 2 or bx + bw <= ax + 2:
        right = bx >= ax + aw - 2
        x_start = ax + aw if right else ax
        x_end = bx if right else bx + bw
        midx = (x_start + x_end) / 2.0
        bx_lo, bx_hi = min(x_start, x_end), max(x_start, x_end)
        blockers = []
        for o in obs:
            if o[1] - pad < acy < o[1] + o[3] + pad and o[0] + o[2] > bx_lo and o[0] < bx_hi:
                blockers.append(o)
            elif o[1] - pad < bcy < o[1] + o[3] + pad and o[0] + o[2] > bx_lo and o[0] < bx_hi:
                blockers.append(o)
        if blockers:
            y_corr = max(4.0, min([ay, by] + [o[1] for o in blockers]) - pad)
            return [(acx, ay), (acx, y_corr), (bcx, y_corr), (bcx, by)]
        return [(x_start, acy), (midx, acy), (midx, bcy), (x_end, bcy)]

    # Target below / above source (vertically stacked)
    if by >= ay + ah - 2 or by + bh <= ay + 2:
        below = by >= ay + ah - 2
        y_start = ay + ah if below else ay
        y_end = by if below else by + bh
        y_lo, y_hi = (min(y_start, y_end), max(y_start, y_end))
        blockers = [o for o in obs if o[0] - pad < acx < o[0] + o[2] + pad
                    and o[1] + o[3] > y_lo + 1 and o[1] < y_hi - 1]
        if blockers:
            x_corr = max(4.0, min([ax, bx] + [o[0] for o in blockers]) - pad)
            return [(ax, acy), (x_corr, acy), (x_corr, bcy), (bx, bcy)]
        midy = (y_start + y_end) / 2.0
        if abs(acx - bcx) < 1.0:
            return [(acx, y_start), (acx, y_end)]
        return [(acx, y_start), (acx, midy), (bcx, midy), (bcx, y_end)]
    return [(acx, acy), (bcx, bcy)]
