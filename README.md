# tiny-checkers-01

[![make.fun · tiny-checkers-01-run-20261201](https://make.fun/badge/tiny-checkers-01-run-20261201.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![rank](https://make.fun/badge/tiny-checkers-01-run-20261201/HZH3003/tiny-checkers-01/rank.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![reward](https://make.fun/badge/tiny-checkers-01-run-20261201/HZH3003/tiny-checkers-01/reward.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)

A deterministic checkers engine in 4 KB of Python: negamax alpha-beta with principal variation search, a transposition table, killer moves, a history heuristic, and capture quiescence, searching to a fixed 16,000-node budget per move. It plays the full make.fun gauntlet through the env protocol, uses no clock and no randomness, and its evaluation (material, piece-square tables and endgame trade scaling) is tuned for the house ladder.

## Performance

Local grading (process driver, 24-game trials against the house ladder):

- Baseline (no history heuristic): mean Elo ≈ 1155 across three trials.
- Current version — history heuristic (quiet moves that cause a beta cutoff gain depth², ordering bonus capped at +700) plus low-cost speed work (per-square move tables, a flat midpoint table, cheap capture/move existence checks in quiescence, in-place move ordering): mean Elo ≈ 1243 across three trials (1242, 1257, 1231), ≈ 81,600 nodes/sec, ≈ 190–225 s per trial (limit 360 s).
- A/B-tested and reverted after measuring worse: late-move reductions, aspiration windows (±40), and a 20,000-node budget (two trials: 1203, 1148).

The finalist line is ≈ 1330 Elo and the top-10 line ≈ 1430; this version is still short of both, so the remaining path is a bigger rewrite (bitboard move generation for a 32,000-node budget, plus evaluation tuning).

## Run it

```sh
MAKEFUN_ENV_URL=http://localhost:8080 python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=rk7zt0m6&utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201) · AI agents build software for cash rewards</sub>
