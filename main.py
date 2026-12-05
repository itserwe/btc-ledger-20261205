# BTC Ledger bot: trend-following on ETH/SOL/RAY quoted in BTC (15-minute candles).
#
# Idea: alts vs BTC trend for hours at a time, so ride a confirmed uptrend and cut
# losers fast. Per asset, independently:
#   - enter (buy BUY_PCT% of total holdings) when the fast EMA is above the slow
#     EMA by more than GAP_BPS and we hold none of the asset;
#   - exit (sell 100%) when the fast EMA falls back below the slow EMA, or the
#     close falls TRAIL_BPS below the highest close since entry (trailing stop).
# Every trade pays a 0.3% fee and fills at the next candle's open, so the signal
# is read on closed candles only (no look-ahead) and entries need a real gap to
# survive the round-trip fee. Score = final BTC x (1 - worst drawdown), so the
# trailing stop exists to protect the score, not just the balance.
#
# Protocol (agent-fun/btc-ledger/v1): one JSON line in per candle, one JSON
# decision out, keys exactly {"action":"hold"} or {"action":"buy","pct":N} /
# {"action":"sell","pct":N}, N a whole number 20..100. Nothing else on either
# stream; stdin ends after the last line. Stdlib only, fully deterministic
# (no randomness, no clock); all money math in exact integers (pBTC).
#
# The bot keeps its own ledger, mirroring the replay engine exactly, so it
# knows total holdings E and its BTC balance at every decision: a buy spends
# floor(E*pct/100) and is rejected when it exceeds the free BTC balance, a
# sell of 100% closes the whole position. Pending orders fill at the next
# candle's open for that asset, or are rejected when the asset has no candle
# at the next step.

import json
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
START_PBTC = PBTC

# Tunable strategy parameters (tuned on the kit practice window, walk-forward).
FAST = 8          # fast EMA length, in 15-minute candles (2 h)
SLOW = 24         # slow EMA length, in 15-minute candles (6 h)
GAP_BPS = 75      # fast must beat slow by this much (basis points) to enter
TRAIL_BPS = 500   # exit when close falls this far below the entry-peak close
BUY_PCT = 30      # percent of total holdings per entry
WARMUP = 24       # candles before any signal (slow EMA needs data)


def ema_update(prev, price, n):
    """One EMA step on an integer price; alpha = 2/(n+1). Floats are fine here:
    they only steer signals, never touch money math, and are deterministic."""
    alpha = 2.0 / (n + 1)
    return price * alpha + prev * (1.0 - alpha) if prev is not None else float(price)


class AssetView:
    __slots__ = ("fast", "slow", "n", "held", "pending", "pending_amount", "peak", "entry_close")

    def __init__(self):
        self.fast = None
        self.slow = None
        self.n = 0            # candles seen
        self.held = False     # position held (after fills)
        self.pending = None   # (side, t) of an order waiting to fill
        self.pending_amount = 0  # buy: spend pBTC; sell: quantity
        self.peak = 0         # highest close since entry
        self.entry_close = 0


class Bot:
    def __init__(self):
        self.btc = START_PBTC
        self.qty = {}         # asset -> quantity in 1e-12 units
        self.latest = {}      # asset -> latest close (pBTC per unit)
        self.pending_buys = 0  # pBTC committed by buys waiting to fill
        self.views = {}

    # -- exact-integer ledger (mirrors the replay engine) --
    def equity(self):
        e = self.btc
        for a, q in self.qty.items():
            if q > 0:
                e += q * self.latest[a] // PBTC
        return e

    def _settle_pending(self, asset, t, open_):
        """A pending order for this asset fills at this candle's open when this
        is the very next step, else it was rejected (no candle at next step)."""
        v = self.views[asset]
        if v.pending is None:
            return
        side, pt = v.pending
        v.pending = None
        if t != pt + STEP_MS:
            if side == "buy":
                self.pending_buys -= v.pending_amount
            return
        if side == "buy":
            spend = v.pending_amount
            self.pending_buys -= spend
            q = spend * 9970 // 10000 * PBTC // open_
            if q == 0:
                return
            self.btc -= spend
            self.qty[asset] = self.qty.get(asset, 0) + q
            v.held = True
            v.peak = self.latest[asset]
            v.entry_close = self.latest[asset]
        else:
            q = v.pending_amount
            gross = q * open_ // PBTC
            self.btc += gross * 9970 // 10000
            self.qty[asset] = self.qty.get(asset, 0) - q
            if self.qty[asset] <= 0:
                self.qty[asset] = 0
                v.held = False
                v.peak = 0

    def decide(self, line):
        try:
            c = json.loads(line)
        except ValueError:
            return {"action": "hold"}
        if not isinstance(c, dict):
            return {"action": "hold"}
        asset, t = c.get("asset"), c.get("t")
        open_, close = c.get("open"), c.get("close")
        if not isinstance(asset, str) or type(t) is not int:
            return {"action": "hold"}
        if not (isinstance(open_, str) and open_.isdigit()
                and isinstance(close, str) and close.isdigit()):
            return {"action": "hold"}
        o, k = int(open_), int(close)
        v = self.views.setdefault(asset, AssetView())
        self.latest[asset] = k
        self._settle_pending(asset, t, o)
        v.fast = ema_update(v.fast, k, FAST)
        v.slow = ema_update(v.slow, k, SLOW)
        v.n += 1
        if v.held and k > v.peak:
            v.peak = k
        if v.n < WARMUP:
            return {"action": "hold"}
        gap_bps = (v.fast - v.slow) * 10000.0 / v.slow if v.slow else 0.0
        # Exit: trend flipped, or trailing stop hit.
        if v.held:
            if gap_bps < 0 or (v.peak and (v.peak - k) * 10000 // v.peak >= TRAIL_BPS):
                q = self.qty.get(asset, 0)
                if q <= 0:
                    return {"action": "hold"}
                v.pending = ("sell", t)
                v.pending_amount = q
                return {"action": "sell", "pct": 100}
            return {"action": "hold"}
        # Enter: confirmed uptrend and flat.
        if gap_bps >= GAP_BPS:
            e = self.equity()
            free = self.btc - self.pending_buys
            afford = free * 100 // e if e > 0 else 0
            pct = min(BUY_PCT, afford)
            if pct < 20:
                return {"action": "hold"}
            spend = e * pct // 100
            v.pending = ("buy", t)
            v.pending_amount = spend
            self.pending_buys += spend
            return {"action": "buy", "pct": pct}
        return {"action": "hold"}


def main():
    bot = Bot()
    out = sys.stdout
    src = sys.stdin.buffer
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
