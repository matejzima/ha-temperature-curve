"""Periodic monotone cubic interpolation over a 24h day.

Uses PCHIP (Fritsch-Butland) tangents with wrap-around at midnight:
- the curve passes exactly through every point
- it never overshoots: between two points the value stays between them
- at a local high/low point the slope is zero, so plateaus look flat
- 23:59 -> 00:00 is continuous and smooth

Pure Python, no Home Assistant imports, so it can be unit tested directly.
The Lovelace card contains a 1:1 JavaScript port of `evaluate`.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Sequence

DAY = 1440.0


def _pchip_slope(d0: float, d1: float, h0: float, h1: float) -> float:
    """Tangent at a point from incoming (d0, h0) and outgoing (d1, h1) secants."""
    if d0 == 0 or d1 == 0 or (d0 > 0) != (d1 > 0):
        return 0.0
    w1 = 2 * h1 + h0
    w2 = h1 + 2 * h0
    return (w1 + w2) / (w1 / d0 + w2 / d1)


def evaluate(points: Sequence[tuple[float, float]], minute: float) -> float:
    """Return the curve value at `minute` (minute of day, any float).

    `points` is a sequence of (minute_of_day, value) with unique minutes.
    """
    if not points:
        raise ValueError("Curve needs at least one point")
    pts = sorted(points)
    n = len(pts)
    if n == 1:
        return float(pts[0][1])

    xs = [float(p[0]) for p in pts]
    ys = [float(p[1]) for p in pts]
    # Interval i goes from point i to point i+1; the last one wraps over midnight.
    h = [(xs[(i + 1) % n] - xs[i]) % DAY for i in range(n)]
    d = [(ys[(i + 1) % n] - ys[i]) / h[i] for i in range(n)]
    m = [_pchip_slope(d[i - 1], d[i], h[i - 1], h[i]) for i in range(n)]

    t = minute % DAY
    i = bisect_right(xs, t) - 1
    if i < 0:  # before the first point -> still in the wrap interval
        i = n - 1
    j = (i + 1) % n
    hi = h[i]
    s = ((t - xs[i]) % DAY) / hi
    s2 = s * s
    s3 = s2 * s
    return (
        (2 * s3 - 3 * s2 + 1) * ys[i]
        + (s3 - 2 * s2 + s) * hi * m[i]
        + (-2 * s3 + 3 * s2) * ys[j]
        + (s3 - s2) * hi * m[j]
    )


def next_point(
    points: Sequence[tuple[float, float]], minute: float
) -> tuple[float, float] | None:
    """Return the first point strictly after `minute`, wrapping to tomorrow."""
    if not points:
        return None
    pts = sorted(points)
    for p in pts:
        if p[0] > minute:
            return p
    return pts[0]
