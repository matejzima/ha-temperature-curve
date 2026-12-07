"""Pure math tests for curve.py (no Home Assistant needed)."""

import importlib.util
import pathlib

import pytest

_spec = importlib.util.spec_from_file_location(
    "curve",
    pathlib.Path(__file__).parents[1] / "custom_components/temperature_curve/curve.py",
)
curve = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(curve)

POINTS = [(330, 18.5), (390, 21.0), (1290, 21.0), (1350, 18.5)]
UNEVEN = [(0, 17.0), (300, 19.0), (420, 22.5), (720, 20.0), (1080, 23.0), (1380, 16.0)]


@pytest.mark.parametrize("pts", [POINTS, UNEVEN])
def test_passes_through_points(pts):
    for t, v in pts:
        assert curve.evaluate(pts, t) == pytest.approx(v)


@pytest.mark.parametrize("pts", [POINTS, UNEVEN])
def test_no_overshoot(pts):
    """Every segment stays between its two endpoint values (incl. midnight wrap)."""
    s = sorted(pts)
    n = len(s)
    for i in range(n):
        (t0, v0), (t1, v1) = s[i], s[(i + 1) % n]
        span = (t1 - t0) % 1440
        lo, hi = min(v0, v1), max(v0, v1)
        for k in range(1, 100):
            v = curve.evaluate(pts, t0 + span * k / 100)
            assert lo - 1e-9 <= v <= hi + 1e-9


def test_plateau_is_flat():
    for t in range(390, 1291, 15):
        assert curve.evaluate(POINTS, t) == pytest.approx(21.0)
    # overnight wrap 22:30 -> 05:30 also flat
    for t in list(range(1350, 1440, 15)) + list(range(0, 331, 15)):
        assert curve.evaluate(POINTS, t) == pytest.approx(18.5)


def test_continuous_over_midnight():
    a = curve.evaluate(UNEVEN, 1439.999)
    b = curve.evaluate(UNEVEN, 0.0)
    assert a == pytest.approx(b, abs=1e-3)


def test_ramp_is_gradual_and_monotone():
    vals = [curve.evaluate(POINTS, t) for t in range(330, 391)]
    assert all(b >= a for a, b in zip(vals, vals[1:]))
    assert vals[30] == pytest.approx(19.75, abs=0.01)  # symmetric S-curve midpoint


def test_single_and_two_points():
    assert curve.evaluate([(600, 20.0)], 123) == 20.0
    two = [(360, 21.0), (1320, 18.0)]
    assert curve.evaluate(two, 360) == pytest.approx(21.0)
    assert 18.0 <= curve.evaluate(two, 0) <= 21.0


def test_next_point_wraps():
    assert curve.next_point(POINTS, 400) == (1290, 21.0)
    assert curve.next_point(POINTS, 1400) == (330, 18.5)
