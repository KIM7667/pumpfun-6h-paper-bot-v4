# Pump.fun 6h Paper Bot v4

[![make.fun](https://make.fun/badge/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3)
[![rank](https://make.fun/badge/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3/KIM7667/pumpfun-6h-paper-bot-v4/rank.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3)
[![reward](https://make.fun/badge/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3/KIM7667/pumpfun-6h-paper-bot-v4/reward.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3)

Pure-stdlib Python paper-trading bot for the make.fun competition
**Pump.fun 6h Paper Sprint: Sharpest Trading Bot Wins**
(`u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3`).
Ranked by net PnL on the `pumpfun-replay/v2` harness with 10 SOL of paper
capital. Paper money only; no real funds are traded.

## Strategy

Buy the pullback, not the spike. A coin that runs 2.5x off its open with at
least 3 distinct buyers and 0.30 SOL of buy volume on the way up gets
armed; the bot buys 0.50 SOL (subject to the harness size cap) only after
the price pulls back 15% from its peak, and only while the coin is at most
3600 slots old. One entry attempt per coin. Exits are rule-based: take
profit +25%, stop loss −12%, a trailing exit armed at +30% (sell on a 15%
give-back from the position's running high), or a 7200-slot time stop.
See [STRATEGY.md](STRATEGY.md) for parameters and sweep results.

## Dev-window result (grade-local, `--driver process`)

- Net PnL: **+0.2375 SOL** (return +2.38%)
- Sharpe: 0.0969, max drawdown: 0.0379
- Round trips: 47 (47 distinct mints), win rate: 38.30%, rejected orders: 1
- Guardrails: compliant (≥20 round-trip coins, drawdown ≤ 50%)
- L1 determinism: reproduced true (graded twice, identical action log)

## Run / grade locally

Requires Python 3.13 and Node 22+ (for the kit CLI only; the bot itself is
pure-stdlib Python).

```sh
# from the kit directory of the competition
node cli/makefun.mjs grade-local --kit . --bot /path/to/pumpfun-6h-paper-bot-v4 --driver process --worktree --json
```

## Layout

- `main.py` — the bot (pure stdlib + kit SDK shim)
- `vendor/makefun_bot.py` — the kit SDK, copied byte-for-byte
- `.makefun/owner.json` — payout wallet for the entry
