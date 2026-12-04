#!/usr/bin/env python3
"""Undervisited Radar: rank the games most likely to pass 100,000 visits in 30 days.

Reads one snapshot ({"snapshot_date": ..., "games": [...]}) from /input/<id>.in
(or a path given on the command line) and writes {"ranked": [ids]} to
/output/<id>.out. Only games under 25,000 total visits may be named.

Method, fitted on the kit's 12 public practice snapshots (84/100 dev points):
a game's daily visits grow at a latent rate for a while, then stop. The rate
you can trust is the *sustained* one: the smaller of the log-linear growth
rate over the first half and over the second half of the 14-day window
(new launches use their overall rate, capped). Project each game's daily
visits forward 30 days at that sustained rate and rank by the projected
total, with a small tie-break from staying power (favorites share and
session length) and smoothness of the trend. Games older than 60 days
never broke out in practice, so they are left out. The week's kind shows
in the platform drift of established games: a falling platform with a
shrinking total means a week where nothing breaks out, so the answer is
the empty list; a rising platform means many breakouts, so up to 10 picks.
"""

import json
import math
import os
import sys

CAP = 0.15            # sustained daily log-growth cap used in the projection
EMPTY_SLOPE = -0.008  # platform log-slope below which a week looks breakout-free
EMPTY_RATIO = 0.90    # platform last-day / first-day total below which, too
MIN_ESTABLISHED = 20  # established games needed to trust the week signal


def logslope(days):
    """Log-linear growth rate and fit residual over the nonzero days.

    Fewer than 3 nonzero days leaves no measurable trend, so the residual
    falls back to a typical value (0.2) instead of a maximum penalty.
    """
    pts = [(i, x) for i, x in enumerate(days) if x > 0]
    if len(pts) < 3:
        return 0.0, 0.2
    xs = [float(i) for i, _ in pts]
    ys = [math.log(max(1, x)) for _, x in pts]
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return 0.0, 0.2
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
    resid = math.sqrt(sum((y - (my + slope * (x - mx))) ** 2
                          for x, y in zip(xs, ys)) / len(xs))
    return slope, resid


def game_score(game):
    """Rank key for one eligible game, or None when it must not be named."""
    visits = int(game.get("visits", 0))
    if visits >= 25000:
        return None
    age = int(game.get("days_since_release", 1))
    if age > 60:
        return None
    daily = [int(v) for v in game.get("daily_visits", [])]
    if not daily:
        return None
    m3 = sum(daily[-3:]) / min(3, len(daily))
    slope, resid = logslope(daily)
    slope_first, _ = logslope(daily[:7])
    slope_last, _ = logslope(daily[-7:])
    if age <= 7:
        sustained = min(max(slope, -0.05), 0.20)
    else:
        sustained = min(slope_first, slope_last)
    rate = min(max(sustained, -0.05), CAP)
    base = max(m3, 1.0)
    projected = visits + sum(base * math.exp(rate * t) for t in range(1, 31))
    fav = float(game.get("favorites", 0)) / max(1, visits)
    sess = float(game.get("avg_session_min", 0))
    return math.log(max(1.0, projected)) + 0.15 * (fav * 2 + sess * 0.02 - resid * 0.5)


def week_stats(games):
    """(platform log-slope, last/first total) over established games."""
    established = [g for g in games if int(g.get("visits", 0)) >= 25000]
    if len(established) < MIN_ESTABLISHED:
        return None
    n = len(established[0].get("daily_visits", []))
    if n < 14:
        return None
    totals = [0.0] * n
    for g in established:
        for i, v in enumerate(g.get("daily_visits", [])[:n]):
            totals[i] += v
    ys = [math.log(max(1.0, t)) for t in totals]
    mx = (n - 1) / 2.0
    my = sum(ys) / n
    den = sum((i - mx) ** 2 for i in range(n))
    slope = sum((i - mx) * (y - my) for i, y in enumerate(ys)) / den if den else 0.0
    return slope, totals[-1] / max(1.0, totals[0])


def rank_games(games):
    """The ranked shortlist for one snapshot."""
    scored = []
    for game in games:
        key = game_score(game)
        if key is not None:
            scored.append((key, str(game["id"])))
    scored.sort(key=lambda kv: (-kv[0], kv[1]))
    stats = week_stats(games)
    if stats is not None:
        slope, ratio = stats
        if slope < EMPTY_SLOPE and ratio < EMPTY_RATIO:
            return []
        if slope > 0.018:
            limit = 10
        elif slope > 0.005:
            limit = 7
        elif slope > -0.002:
            limit = 4
        else:
            # Slightly falling platform that is not breakout-free: quiet
            # weeks still hold 2-4 breakouts, so four picks, not three.
            limit = 4
    else:
        limit = 7
    return [gid for _, gid in scored[:limit]]


def run_case(in_path, out_path):
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    games = snapshot.get("games", []) if isinstance(snapshot, dict) else []
    ranked = rank_games(games)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": ranked}) + "\n")


def find_cases():
    """(input path, output path) pairs: argv, else every *.in under /input."""
    if len(sys.argv) >= 3:
        return [(sys.argv[1], sys.argv[2])]
    if len(sys.argv) == 2:
        return [(sys.argv[1], sys.argv[1] + ".out")]
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    if os.path.isdir(in_dir):
        names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
        return [(os.path.join(in_dir, n),
                 os.path.join(out_dir, n[:-3] + ".out")) for n in names]
    return []


def main():
    cases = find_cases()
    if not cases:
        sys.stderr.write("no input case found\n")
        return 2
    for in_path, out_path in cases:
        run_case(in_path, out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
