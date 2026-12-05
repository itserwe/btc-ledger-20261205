# BTC Ledger bot

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/itserwe/btc-ledger-20261205/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/itserwe/btc-ledger-20261205/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Entry for [BTC Ledger: Trade 3 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) ($50, 3 places).

A paper-money bot that starts with 1 BTC and trades ETH, SOL and RAY against
BTC on 15-minute candles. One trend-follower per asset: buy 30% of holdings
when the fast EMA (8 bars) beats the slow EMA (24 bars) by more than 75 bps,
sell everything when the trend flips or the close falls 5% below its
entry-peak. Stdlib-only Python, deterministic, no network, no real money.

Practice window (kit, 1–4 Dec 2026): **score 1.0359 BTC** (final 1.0547 BTC,
worst drawdown 1.78%, 5 trades, 0 rejected) — verified with
`makefun grade-local`, L1 regrade reproduced byte for byte.

See [STRATEGY.md](STRATEGY.md) for the full reasoning. Run it as the grader
does: `python3 -P -s main.py` reads candle lines on stdin, writes one
decision line per candle on stdout.
