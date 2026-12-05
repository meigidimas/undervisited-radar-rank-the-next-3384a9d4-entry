#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games most likely to pass 100,000 visits
within 30 days of the snapshot.

Reads one snapshot (JSON: {"snapshot_date": ..., "games": [...]}) and writes a
ranked shortlist of at most 10 eligible game ids (visits < 25,000).

Usage: python3 main.py [input.json] [output.json]
With no arguments it reads the single *.in file in /input and writes
/output/<id>.out, the way the make.fun program/v1 harness mounts each case.
No network, no randomness: the same input always yields the same bytes.

How it picks, from the kit's practice snapshots:
- A breakout keeps multiplying after the snapshot (median gain about 10x what
  its last-3-days level alone would give in 30 days), while an ordinary game
  roughly holds its level. So the signal is smooth exponential growth, not
  level alone and not a single-day spike.
- Level is the median of the last 5 days, which a one-day spike cannot move.
- Growth is the slope of a log-linear fit of daily visits over the whole
  window; its R^2 separates smooth growers (R^2 near 0.9) from flat games
  with one spike day (R^2 near 0.3). Games below R^2 0.7 are not picked.
- Staying power shows noisily in the favorites share and the session length,
  so both nudge the score a little.
- Games with fewer than 3 nonzero days get only a small fallback score:
  a launch with a day or two of history is a lottery ticket, not a pick.
- Some weeks nothing breaks out at all. Those weeks show up in the whole
  platform: few games growing at all and a negative median slope. When both
  platform signals say the week is dead, the answer is the empty list,
  which is the only passing answer for such a week.
- The list length adapts: only games clearing an absolute bar and a bar
  relative to the best candidate are listed, capped by how many credible
  growers the snapshot holds, with at most 4 picks from falling games.
"""
import json
import math
import os
import sys

MAX_PICKS = 10
ELIGIBLE_VISITS = 25000
# A pick must clear both bars: this absolute score and this share of the best.
ABS_BAR = 800.0
REL_BAR = 0.2
# A game needs this much of its log-linear fit to be real growth, not noise.
R2_GATE = 0.7
MAX_FALLING_PICKS = 4
# Platform signals for a week where nothing breaks out (empty list wins).
DEAD_FRAC_POS = 0.16
DEAD_MED_SLOPE = -0.010


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    if n == 0:
        return 0.0
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2.0


def log_fit(days):
    """Log-linear fit of daily visits against day index, nonzero days only.

    Returns (slope, r2, n): slope is log growth per day, r2 how straight the
    growth is, n how many nonzero days support the fit.
    """
    pts = [(i, math.log(v)) for i, v in enumerate(days) if v > 0]
    n = len(pts)
    if n < 3:
        return 0.0, 0.0, n
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    sxx = sum((p[0] - mx) ** 2 for p in pts)
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pts)
    syy = sum((p[1] - my) ** 2 for p in pts)
    slope = sxy / sxx if sxx else 0.0
    r2 = (sxy * sxy) / (sxx * syy) if sxx and syy else 0.0
    return slope, r2, n


def score_game(g):
    """Score one eligible game. Returns (score, slope, strong).

    strong marks a credible grower (smooth fit, rising, real recent level);
    the pick cap follows how many of those the snapshot holds.
    """
    d = g.get("daily_visits") or []
    visits = g.get("visits") or 0
    if not d:
        return 0.0, 0.0, False
    slope, r2, n = log_fit(d)
    if n < 3:
        # A day or two of history is not enough to trust: low fallback only.
        return 0.2 * d[-1], slope, False
    if r2 < R2_GATE:
        return 0.0, slope, False
    # Level from the last 5 days the game actually had visits: a young game
    # carries zeros from before its release in that window, and they would
    # drag its level down; a game whose last day is zero is dying, so it
    # keeps its raw (low) median instead.
    nz = [v for v in d if v > 0]
    level = median(nz[-5:]) if d[-1] > 0 else median(d[-5:])
    # A fit on few points can look straight by chance; shrink its weight.
    r2a = r2 * min(1.0, (n - 2) / 5.0)
    growth = 1.0 + max(-0.05, min(0.35, slope))
    fav = (g.get("favorites") or 0) / visits if visits else 0.0
    sess = min(g.get("avg_session_min") or 0.0, 20.0)
    score = level * growth ** 10 * r2a ** 4 * (0.7 + 3.0 * fav) * (0.8 + 0.02 * sess)
    strong = slope >= 0.1 and sum(d[-3:]) / 3.0 >= 200
    return score, slope, strong


def rank(snap):
    games = [g for g in snap.get("games", []) if (g.get("visits") or 0) < ELIGIBLE_VISITS]
    # Platform signals over the eligible games with a week of history.
    slopes = []
    for g in games:
        slope, _r2, n = log_fit(g.get("daily_visits") or [])
        if n >= 7:
            slopes.append(slope)
    slopes.sort()
    med = slopes[len(slopes) // 2] if slopes else 0.0
    frac_pos = sum(1 for s in slopes if s > 0.05) / len(slopes) if slopes else 0.0
    if frac_pos < DEAD_FRAC_POS and med < DEAD_MED_SLOPE:
        return []
    scored = []
    strong = 0
    for g in games:
        s, slope, is_strong = score_game(g)
        if is_strong:
            strong += 1
        scored.append((s, slope, g["id"]))
    scored.sort(key=lambda t: -t[0])
    top = scored[0][0] if scored else 0.0
    cap = max(2, min(MAX_PICKS, strong))
    ranked = []
    falling = 0
    for s, slope, gid in scored:
        if len(ranked) >= cap:
            break
        if s < ABS_BAR or s < REL_BAR * top:
            break
        if slope < 0:
            if falling >= MAX_FALLING_PICKS:
                continue
            falling += 1
        ranked.append(gid)
    return ranked


def main(argv):
    if len(argv) >= 3:
        in_path, out_path = argv[1], argv[2]
    else:
        ins = sorted(f for f in os.listdir("/input") if f.endswith(".in"))
        in_path = os.path.join("/input", ins[0])
        out_path = os.path.join("/output", ins[0][:-3] + ".out")
    with open(in_path, "r", encoding="utf-8") as f:
        snap = json.load(f)
    ranked = rank(snap)
    parent = os.path.dirname(out_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"ranked": ranked}, f)
        f.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
