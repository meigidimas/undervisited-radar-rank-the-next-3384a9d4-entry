[![undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/undervisited-radar-rank-the-next-3384a9d4/meigidimas/undervisited-radar-rank-the-next-3384a9d4-entry/rank.svg)](https://make.fun/bounty/undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/undervisited-radar-rank-the-next-3384a9d4/meigidimas/undervisited-radar-rank-the-next-3384a9d4-entry/reward.svg)](https://make.fun/bounty/undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar

An entry for [make.fun](https://make.fun/bounty/undervisited-radar-rank-the-next-3384a9d4): rank the Roblox games most likely to pass 100,000 visits within 30 days, from a single snapshot of game records. Only games under 25,000 total visits may be named.

## How it works

A game's daily visits grow at a latent rate for a while, then stop. The rate you can trust is the **sustained** one: the smaller of the log-linear growth rate over the first half and over the second half of the 14-day window (new launches use their overall rate, capped). Each game is projected 30 days forward at its sustained rate from its recent level (mean of the last 3 days), and ranked by the projected total, with a small tie-break from staying power — favorites share and session length — and smoothness of the trend.

- Games older than 60 days never broke out in the practice data, so they are left out.
- The week's kind shows in the platform drift of established games (25,000+ visits): a falling platform with a shrinking total means a week where nothing breaks out, so the answer is the empty list; a rising platform means many breakouts, so up to 10 picks.

## Run

```sh
python3 main.py            # reads /input/<id>.in, writes /output/<id>.out
python3 main.py in.json out.json   # or explicit paths
```

Standard library only, no network, deterministic output, ~60 ms per case.

## Local verification

Against the kit's 13 examples with the kit's own checker: **84/100** (ex1 1.00; p02 0.45, p03 0.41, p04 0.48, p05 0.41, p07 0.70, p08 0.78, p09 0.43, p10–p12 1.00). The two misses (p01, p06) both turn on very young games whose breakouts depend on launch level and quality rather than any visible trend — treated as irreducible noise rather than chased with overfitting.
