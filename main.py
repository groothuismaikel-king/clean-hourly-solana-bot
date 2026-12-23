"""Capitulation Basket + Gated Snapback/Trend: hourly Solana paper bot.

Strategy (deterministic, long-only, paper money):
- Universe: the 7 harness symbols minus JITOSOL (a near-perfect SOL duplicate
  in a shallower pool, so it only adds price impact).
- Capitulation basket: when the median symbol is down hard over 6h/12h, buy
  the four deepest fallers (volatility-adjusted) at 24% of equity each --
  concentrated, near the 25% weight cap, instead of diversified timidity.
- Individual snapback: a single name down >=5% in 6h with RSI(14) <= 32.
- Trend pullback: only in a confirmed uptrend (median 24h return >= +4%),
  buy strong names on a shallow 3h pullback; never chase a vertical move.
- Profit lock: sell half at +2%, trail the rest 1.8% under its peak close,
  full exit at +5%, disaster stop -6%, time exit after 32 bars.
- Guardrail fallback: if almost nothing has traded by bar 44, take a
  regime-sized basket (small in a falling market) so the minimum-trades
  guardrail is met without betting the account on a non-signal.
Cash is a position: outside these gates the bot sits out, which is how it
beats buy-and-hold in a falling window.
"""
import math
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SKIP = {"JITOSOL"}
WEIGHT = 0.24
MAX_POS = 4
CAP_MED_R12 = -0.04
CAP_MED_R6 = -0.03
INDIV_R6 = -0.05
PART_AT = 0.02
TARGET = 0.05
TRAIL = 0.018
STOP = -0.06
HOLD = 32
COOLDOWN = 14
FALLBACK_BAR = 44
SLIPPAGE_BPS = 400

hist = {}
pos = {}
cool = {}
seq = -1
last_basket = -99
fills_seen = 0


def rsi(closes, period=14):
    if len(closes) < 3:
        return 50.0
    p = min(period, len(closes) - 1)
    gains = losses = 0.0
    for i in range(len(closes) - p, len(closes)):
        d = closes[i] - closes[i - 1]
        gains += max(d, 0.0)
        losses += max(-d, 0.0)
    if losses == 0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + gains / losses)


def features(closes):
    def ret(m):
        return closes[-1] / closes[-1 - m] - 1.0 if len(closes) > m else closes[-1] / closes[0] - 1.0

    rets = [math.log(closes[i] / closes[i - 1]) for i in range(max(1, len(closes) - 12), len(closes))]
    vol = statistics.pstdev(rets) if len(rets) > 2 else 0.008
    return {
        "r1": ret(1), "r3": ret(3), "r6": ret(6), "r12": ret(12), "r24": ret(24),
        "rsi": rsi(closes), "vol": max(vol, 0.002),
    }


def on_batch(state, batch):
    global seq, last_basket, fills_seen
    seq = state.seq
    fills_seen += sum(1 for f in batch.get("fills", []) if f.get("status") == "filled")
    for bar in batch["bars"]:
        sym = bar["symbol"]
        meta = state.symbols[sym]
        price = int(bar["c"]) / 10 ** meta["price_scale"]
        hist.setdefault(sym, []).append(price)
    if state.warming_up:
        return []
    orders = []
    selling = set()
    held = state.positions
    # --- exits: profit lock first, then target/trail/stop/time ---
    for sym in list(held):
        m = pos.get(sym)
        if m is None or sym not in hist:
            continue
        close = hist[sym][-1]
        gain = close / m["entry"] - 1.0
        m["peak"] = max(m["peak"], close)
        drawdown = 1.0 - close / m["peak"]
        age = seq - m["bar"]
        qty = held[sym].qty
        if not m["part_done"] and gain >= PART_AT:
            orders.append({"side": "sell", "symbol": sym, "qty": qty // 2,
                           "max_slippage_bps": SLIPPAGE_BPS})
            m["part_done"] = True
        elif gain >= TARGET or (gain >= PART_AT and drawdown >= TRAIL) \
                or gain <= STOP or age >= HOLD:
            orders.append({"side": "sell", "symbol": sym, "qty": qty,
                           "max_slippage_bps": SLIPPAGE_BPS})
            selling.add(sym)
            cool[sym] = seq
            del pos[sym]
    # --- features over the tradable universe ---
    feats = {s: features(h) for s, h in hist.items() if s not in SKIP and len(h) >= 7}
    if not feats:
        return orders

    def med(key):
        return statistics.median(f[key] for f in feats.values())

    open_pos = len([s for s in held if s not in selling])
    slots = MAX_POS - open_pos
    buys = []
    capitulation = med("r12") <= CAP_MED_R12 or med("r6") <= CAP_MED_R6
    if capitulation and seq - last_basket >= COOLDOWN and slots > 0:
        ranked = sorted(feats, key=lambda s: feats[s]["r12"] / (feats[s]["vol"] * math.sqrt(12)))
        buys = [(s, "snap") for s in ranked
                if s not in held and seq - cool.get(s, -99) > 6][:slots]
        if buys:
            last_basket = seq
    if not buys and slots > 0:
        for sym, f in feats.items():
            if sym in held or seq - cool.get(sym, -99) <= 6:
                continue
            if f["r6"] <= INDIV_R6 and f["rsi"] <= 32:
                buys.append((sym, "snap"))
        buys = buys[:slots]
    if not buys and slots > 0 and (med("r24") >= 0.04 or med("r12") >= 0.02):
        for sym in sorted(feats, key=lambda s: -feats[s]["r12"]):
            f = feats[sym]
            if sym not in held and f["r12"] >= 0.02 and -0.018 <= f["r3"] <= 0.006:
                buys.append((sym, "trend"))
        buys = buys[:slots]
    fallback = False
    if not buys and slots > 0 and seq >= FALLBACK_BAR and fills_seen < 8 and open_pos == 0:
        ranked = sorted(feats, key=lambda s: feats[s]["r12"])
        buys = [(s, "snap") for s in ranked[:4]]
        last_basket = seq
        fallback = True
    spend = 0
    for sym, kind in buys:
        weight = WEIGHT
        if fallback and med("r12") < -0.03 and not capitulation:
            weight = 0.07
        room = state.weight_room(sym)
        notional = int(min(weight * state.equity, state.cash - spend, room))
        if notional < 300_000_000:  # $300 floor; below this impact/fees dominate
            continue
        orders.append({"side": "buy", "symbol": sym,
                       "notional_quote_units": notional,
                       "max_slippage_bps": SLIPPAGE_BPS})
        spend += notional
        pos[sym] = {"entry": hist[sym][-1], "peak": hist[sym][-1],
                    "bar": seq, "kind": kind, "part_done": False}
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
