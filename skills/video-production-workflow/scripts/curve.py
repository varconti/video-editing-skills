#!/usr/bin/env python3
"""Convert a CSS cubic Bézier to After Effects temporal ease for one non-spatial scalar."""
import argparse
from fractions import Fraction
import json
import math


def cubic(t, a, b):
    u = 1 - t
    return 3 * u * t * (u * a + t * b) + t**3


def progress(x, x1, y1, x2, y2):
    # Frame time is x, not the Bézier parameter. Invert x(t) by bisection.
    lo, hi = 0.0, 1.0
    for _ in range(54):
        t = (lo + hi) / 2
        at = cubic(t, x1, x2)
        if at == x:
            break
        if at < x:
            lo = t
        else:
            hi = t
    return cubic(t, y1, y2)


def peak_interval(start, end, curve):
    n = end - start
    if curve[::2] == curve[1::2]:
        return start, n, 1 / n
    previous = best = 0.0
    frame, ties = start, 0
    for i in range(1, n + 1):
        current = 1.0 if i == n else progress(i / n, *curve)
        step = current - previous
        previous = current
        if math.isclose(step, best, rel_tol=1e-10, abs_tol=1e-14):
            ties += 1
        elif step > best:
            frame, ties, best = start + i - 1, 1, step
    return frame, ties, best


def convert(fps, frames, values, bezier):
    rate = Fraction(fps)
    start, end = frames
    first, last = values
    x1, y1, x2, y2 = bezier
    if rate <= 0 or end <= start:
        raise ValueError("Use positive fps and increasing integer frame numbers")
    if first == last or not math.isfinite(last - first):
        raise ValueError("Use two distinct, finite scalar values with a finite difference")
    if not (0.001 <= x1 <= 1 and 0 <= x2 <= 0.999):
        raise ValueError("AE influence must be 0.1–100%. Use x1 in [0.001, 1] and x2 in [0, 0.999]")
    if x1 == 1 and x2 == 0:
        raise ValueError("Time derivative vanishes at the midpoint. Use shorter handles")
    if not (0 <= y1 <= 1 and 0 <= y2 <= 1):
        raise ValueError("Use y1 and y2 in [0, 1] for monotone motion without overshoot")

    duration = (end - start) / rate
    average = (last - first) / float(duration)
    if not math.isfinite(average) or average == 0:
        raise ValueError("Speed outside numeric range")
    frame, ties, step = peak_interval(start, end, bezier)

    def ease(dx, dy):
        return dict(speed=average * (dy / dx) if dy else 0.0, influence=round(100 * dx, 12))

    return dict(fps=str(rate), frames=frames, values=values, bezier=bezier,
                durationSeconds=float(duration), outgoing=ease(x1, y1), incoming=ease(1 - x2, 1 - y2),
                peak=dict(frameInterval=[frame, frame + 1], tiedIntervals=ties,
                          speed=step * (last - first) * float(rate)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Example
  python3 scripts/curve.py --fps 24000/1001 --frames 48 72 --values 100 0 --bezier .42 0 .58 1

Use KeyframeEase(speed, influence) on the first key's outgoing and last key's
incoming handles. Preserve the opposite handles. Speeds are signed units/s.
The peak is the first frame pair with maximum absolute average speed for
match cuts or SFX. tiedIntervals includes that pair. No AE project is opened.""")
    p.add_argument("--fps", required=True, help="Positive frame rate, e.g. 24 or 30000/1001")
    p.add_argument("--frames", nargs=2, required=True, type=int, metavar=("START", "END"),
                   help="Absolute keyframe numbers, END > START")
    p.add_argument("--values", nargs=2, required=True, type=float, metavar=("FROM", "TO"),
                   help="Distinct scalar values, e.g. opacity or separated X Position")
    p.add_argument("--bezier", nargs=4, required=True, type=float, metavar=("X1", "Y1", "X2", "Y2"),
                   help="Controls in [0,1], AE influence 0.1–100%%, no vertical time tangent")
    try:
        print(json.dumps(convert(**vars(p.parse_args())), indent=2, allow_nan=False))
    except (ValueError, ZeroDivisionError, OverflowError) as exc:
        p.error(str(exc))
