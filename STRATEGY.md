# STRATEGY.md — BTC Ledger bot

## The market, in one paragraph
The bot starts with 1 BTC of paper money and trades ETH, SOL and RAY against
BTC on 15-minute candles. Every trade pays a 0.3% fee, fills at the next
candle's open, and must be at least 20% of total holdings. The score is
final BTC x (1 - worst drawdown), so a trade has to earn its fee twice over:
once in BTC, once in the drawdown it risks.

## How it decides
One independent trend-follower per asset, on closed candles only (the signal
for a candle is read after it closes, so there is no look-ahead):

- **Enter** — buy 30% of total holdings when the fast EMA (8 candles, 2 h)
  sits above the slow EMA (24 candles, 6 h) by more than 75 basis points.
  The gap requirement keeps it out of sideways chop, where the 0.6%
  round-trip fee would eat every whipsaw.
- **Exit** — sell 100% when the fast EMA falls back below the slow EMA
  (trend flipped), or when the close falls 5% below the highest close since
  entry (trailing stop). The stop is wide on purpose: on 15-minute candles
  the noise is ~0.3-0.5% per bar, so a tight stop just donates fees.
- **No signal** — hold. No trade is taken in the first 24 candles while the
  slow EMA warms up.

## Position sizing and the ledger
The bot keeps its own exact-integer ledger (pBTC, no floats) mirroring the
replay engine: BTC balance, quantities, pending orders, latest closes. A buy
spends floor(E x pct / 100) of total holdings E; if the free BTC balance
cannot afford 20% of E, it holds instead of sending an order the replay
would reject. A sell of 100% always closes the whole position. Pending
orders are settled at the next candle's open for that asset, exactly as the
engine does, so the bot's view of its holdings never drifts from the
replay's.

## Why this shape
On the kit's practice window (1-4 Dec 2026, 288 steps) all three alts rose
7-10% against BTC with shallow pullbacks, so the winning shape is "catch a
real trend, then sit on it": few trades, wide stop, no leverage, no
re-entry chasing. The baseline momentum bot trades 440 times on the same
window and scores 0.62 BTC; this bot trades 5 times and scores 1.036 BTC
(final 1.055 BTC, worst drawdown 1.78%). The parameters were tuned on the
practice window and checked walk-forward (first 48 h vs last 24 h); the
score is flat (1.033-1.036) across the whole neighbourhood of the chosen
parameters, not a spike at one point — which matters, because the final
window (11-14 Dec) is different data.

## Risks, stated plainly
- If the final 72 hours are choppy or down-trending, the bot trades little
  or nothing and finishes near 1.0 BTC; the trailing stop and the gap filter
  cap the downside, they cannot manufacture an uptrend.
- The final window is recorded after entries close, so no parameter here is
  fitted to it — only to the practice window, and only loosely.
- The bot never touches a real wallet, real money, or the network: it reads
  candle lines on stdin and writes one decision line per candle on stdout.
