# Strategy notes

## Entry

For every mint the bot remembers the open price (first price seen), the
running peak, and a demand snapshot (distinct buyers, total buy volume)
taken at the moment the peak last moved. A coin becomes buyable when all
of these hold on the same batch:

- peak ≥ 2.5x open price
- ≥ 3 distinct buyers and ≥ 0.30 SOL buy volume before that peak
- current price ≤ 85% of the peak (a 15% pullback; a new high restarts
  the wait because the peak, and the snapshot, move)
- coin age ≤ 3600 slots, never attempted before, not already held

Size is 0.50 SOL, reduced to the harness per-order cap
(`max_buy_lamports`) when that is smaller; entries under 0.01 SOL are
skipped. Buy slippage cap 2000 bps.

## Exit

Measured against the position's average entry price
(`cost_lamports / token_amount`):

- take profit at +25%
- stop loss at −12%
- trailing exit: arms once the position has been +30%, sells on a 15%
  give-back from the position's running high
- time stop after 7200 slots held

Sell slippage cap 10000 bps so exits always go through. At most one sell
per position is sent.

## Parameter sweep (dev window, grade-local)

The starting point (peak 3.5x, TP +40%, SL −5%) lost −0.582 SOL over 29
round trips on this dev window. A small sweep around it (stake, TP, SL,
pullback, peak multiple) found a broad positive neighbourhood rather
than a single spike, e.g.:

| Variant | Net PnL (SOL) | Round trips | Win rate | Max DD |
| --- | ---: | ---: | ---: | ---: |
| peak 3.5x, TP +40%, SL −5% (start) | −0.582 | 29 | 17.2% | 10.1% |
| peak 3.5x, TP +25%, SL −8% | −0.199 | 29 | 27.6% | 6.9% |
| peak 2.5x, TP +40%, SL −5% | −0.252 | 47 | 17.0% | 7.4% |
| peak 2.5x, TP +25%, SL −8% | +0.194 | 47 | 29.8% | 5.0% |
| peak 2.5x, TP +20%, SL −8% | +0.138 | 47 | 38.3% | 4.6% |
| peak 3.0x, TP +25%, SL −8% | +0.070 | 39 | 30.8% | 6.6% |
| **peak 2.5x, TP +25%, SL −12% (shipped)** | **+0.238** | **47** | **38.3%** | **3.8%** |
| peak 2.5x, TP +25%, SL −15% | +0.062 | 47 | 40.4% | 5.0% |
| peak 2.5x, TP +30%, SL −12% | +0.066 | 47 | 34.0% | 4.2% |
| peak 2.7x, TP +25%, SL −12% | +0.053 | 43 | 34.9% | 6.1% |

Neighbours of the shipped point stay positive, which is why it was
chosen over the exact dev maximum of any single knob. The dev window is
one sample: the 90% bootstrap interval for the shipped bot is wide
(−0.68 … +1.15 SOL), and net PnL without its 3 best coins is −0.27 SOL.

## Determinism

Pure function of the batch stream: no clock, environment, network or
randomness; iteration order follows event/position insertion order.
Grade-local L1 check reproduced the action log byte-for-byte.
