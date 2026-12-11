"""Pullback bot for the make.fun Pump.fun 6h Paper Sprint (pumpfun-replay/v2).

Idea: most fresh pump.fun coins that spike hard keep some momentum, but
buying the spike itself means paying the top. So this bot only watches a
coin until it has proven demand -- price at least 2.5x its open, at least
three distinct buyers and 0.30 SOL of buy volume on the way up -- and then
waits for the first real dip: a 15% pullback from the running peak. It
buys that dip once per coin, young coins only, and manages the position
with fixed rules (take profit, stop loss, a trailing exit once the trade
is well in profit, and a time stop). Everything is a pure function of the
batch stream: no clock, no environment, no randomness.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402

SOL = makefun_bot.LAMPORTS_PER_SOL

# --- entry parameters -------------------------------------------------------
STAKE_LAMPORTS = SOL // 2            # 0.50 SOL target size (capped by harness)
MIN_STAKE_LAMPORTS = SOL // 100      # skip dust entries below 0.01 SOL
PEAK_MULTIPLE = 2.5                  # peak must reach 2.5x the open price
PULLBACK = 0.85                      # buy at <= 85% of the peak price
MIN_BUYERS = 3                       # distinct buyers seen on the way up
MIN_BUY_VOLUME = 30 * SOL // 100     # 0.30 SOL of buys on the way up
MAX_AGE_SLOTS = 3600                 # only young coins
BUY_SLIPPAGE_BPS = 2000

# --- exit parameters --------------------------------------------------------
TAKE_PROFIT = 1.25                   # +25% vs average entry price
STOP_LOSS = 0.88                     # -12% vs average entry price
TRAIL_ARM = 1.30                     # trailing exit arms at +30%
TRAIL_GIVEBACK = 0.85                # ... and fires 15% below the position peak
MAX_HOLD_SLOTS = 7200                # time stop
SELL_SLIPPAGE_BPS = 10000            # exits always go through


class Coin:
    """What the bot remembers about one mint."""

    __slots__ = (
        "born_slot", "open_price", "peak_price", "buyers_at_peak",
        "volume_at_peak", "buyers", "buy_volume", "attempted",
        "entry_slot", "best_ratio", "sell_sent",
    )

    def __init__(self, slot, price):
        self.born_slot = slot
        self.open_price = price
        self.peak_price = price
        self.buyers = set()
        self.buy_volume = 0
        # Demand snapshot taken when the peak last moved: the entry rule
        # asks for buyers/volume that arrived before the peak, not after.
        self.buyers_at_peak = 0
        self.volume_at_peak = 0
        self.attempted = False       # one entry attempt per coin, ever
        self.entry_slot = None       # slot the position first showed up
        self.best_ratio = 1.0        # best price/entry ratio while held
        self.sell_sent = False


coins = {}


def spot(curve):
    """Quote-per-token price from virtual reserves, or None if unknown."""
    if curve is None or curve.virtual_token_reserves <= 0:
        return None
    if curve.virtual_quote_reserves <= 0:
        return None
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


def observe(state, batch):
    """Fold this batch's events into the per-coin memory.

    Returns the mints whose price moved this batch, in event order.
    """
    moved = []
    seen = set()
    for event in batch["events"]:
        mint = event["mint"]
        curve = state.curves.get(mint)
        price = spot(curve)
        if price is None:
            continue
        coin = coins.get(mint)
        if coin is None:
            born = curve.created_slot
            coin = Coin(born if born is not None else event["slot"], price)
            coins[mint] = coin
        if event["event"] == "TradeEvent" and event.get("is_buy"):
            coin.buyers.add(event.get("user"))
            try:
                coin.buy_volume += int(event.get("quote_amount") or 0)
            except (TypeError, ValueError):
                pass
        if price > coin.peak_price:
            coin.peak_price = price
            coin.buyers_at_peak = len(coin.buyers)
            coin.volume_at_peak = coin.buy_volume
        if mint not in seen:
            seen.add(mint)
            moved.append(mint)
    return moved


def exit_orders(state, budget):
    """Sell orders for held positions that hit an exit rule."""
    orders = []
    for mint, holding in state.positions.items():
        if len(orders) >= budget:
            break
        coin = coins.get(mint)
        if coin is None:
            coin = Coin(state.slot, spot(state.curves.get(mint)) or 1.0)
            coins[mint] = coin
        if coin.entry_slot is None:
            coin.entry_slot = state.slot
            coin.best_ratio = 1.0
        if coin.sell_sent:
            continue
        price = spot(state.curves.get(mint))
        if price is None or holding.token_amount <= 0 or holding.cost_lamports <= 0:
            continue
        entry_price = holding.cost_lamports / holding.token_amount
        ratio = price / entry_price
        if ratio > coin.best_ratio:
            coin.best_ratio = ratio
        trailing = coin.best_ratio >= TRAIL_ARM and ratio <= coin.best_ratio * TRAIL_GIVEBACK
        timed_out = state.slot - coin.entry_slot >= MAX_HOLD_SLOTS
        if ratio >= TAKE_PROFIT or ratio <= STOP_LOSS or trailing or timed_out:
            orders.append({
                "side": "sell",
                "mint": mint,
                "token_amount": holding.token_amount,
                "max_slippage_bps": SELL_SLIPPAGE_BPS,
            })
            coin.sell_sent = True
    # Forget bookkeeping for positions that are gone (sold / flattened).
    for mint, coin in coins.items():
        if coin.entry_slot is not None and mint not in state.positions:
            coin.entry_slot = None
            coin.best_ratio = 1.0
            coin.sell_sent = False
    return orders


def entry_orders(state, moved, budget):
    """Buy orders for coins dipping off a proven peak."""
    caps = state.hello["caps"]
    tx_fee = state.tx_fee_lamports()
    free = state.free_cash_lamports()
    room = caps["max_open_positions"] - state.committed_position_count()
    pending_buys = {p.order["mint"] for p in state.pending.values()
                    if p.order["side"] == "buy"}
    orders = []
    for mint in moved:
        if len(orders) >= budget or room <= 0:
            break
        coin = coins[mint]
        if coin.attempted or mint in state.positions or mint in pending_buys:
            continue
        if state.slot - coin.born_slot > MAX_AGE_SLOTS:
            continue
        if coin.peak_price < PEAK_MULTIPLE * coin.open_price:
            continue
        if coin.buyers_at_peak < MIN_BUYERS or coin.volume_at_peak < MIN_BUY_VOLUME:
            continue
        price = spot(state.curves.get(mint))
        if price is None or price > PULLBACK * coin.peak_price:
            continue
        amount = min(STAKE_LAMPORTS, state.max_buy_lamports(mint))
        if amount < MIN_STAKE_LAMPORTS or free < amount + tx_fee:
            continue
        orders.append({
            "side": "buy",
            "mint": mint,
            "quote_lamports": amount,
            "max_slippage_bps": BUY_SLIPPAGE_BPS,
        })
        coin.attempted = True
        free -= amount + tx_fee
        room -= 1
    return orders


def on_batch(state, batch):
    moved = observe(state, batch)
    budget = state.hello["caps"]["max_orders_per_batch"]
    orders = exit_orders(state, budget)
    orders.extend(entry_orders(state, moved, budget - len(orders)))
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
