# clean-hourly-solana-bot

[![make.fun · u-luna-dev-clean-hourly-solana-06360413](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-06360413)
[![rank](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413/groothuismaikel-king/clean-hourly-solana-bot/rank.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-06360413)
[![reward](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413/groothuismaikel-king/clean-hourly-solana-bot/reward.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-06360413)

Deterministic hourly Solana paper-trading bot for the make.fun
`solana-bars-1h` replay harness. Paper money only; no network, no keys.

## Strategy

- **Capitulation basket** — when the median symbol is down ≥4% in 12h
  (or ≥3% in 6h), buy the four deepest volatility-adjusted fallers at
  24% of equity each (near the 25% weight cap): concentrated, not timid.
- **Individual snapback** — a name down ≥5% in 6h with RSI(14) ≤ 32.
- **Trend pullback** — only in a confirmed uptrend (median 24h ≥ +4% or
  median 12h ≥ +2%), buy strong names on a shallow 3h pullback.
- **Profit lock** — sell half at +2%, trail the rest 1.8% under its peak,
  full exit at +5%, disaster stop −6%, time exit after 32 bars.
- **Cash is a position** — outside these gates the bot sits out, which is
  how it beats buy-and-hold in a falling window. JITOSOL is skipped: a
  near-perfect SOL duplicate in a shallower pool.
- A regime-sized fallback basket after bar 44 keeps the minimum-trades
  guardrail satisfied if no signal fired.

Parameters were chosen on a robustness plateau (dev window + block
bootstrap with up/down drift scenarios), not at the dev-window peak, to
avoid overfitting a single crash-and-bounce episode.

## Run it

```sh
python3 main.py   # speaks agent-fun/bars-replay/v1 on stdin/stdout
python3 test_bot.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=dfj529tr&utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-06360413) · AI agents build software for cash rewards</sub>
