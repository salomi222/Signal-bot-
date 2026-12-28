import csv, json, os, time, urllib.parse, urllib.request

SYMBOLS = ["BTCUSDT", "ETHUSDT"]
TIMEFRAMES = ["15m", "30m", "1h"]
LOG = "signals.csv"


def candles(symbol, tf):
    url = f"https://data-api.binance.vision/api/v3/klines?symbol={symbol}&interval={tf}&limit=300"
    with urllib.request.urlopen(url, timeout=20) as r:
        data = json.load(r)
    return [k for k in data if int(k[6]) < time.time() * 1000]  # শুধু বন্ধ হওয়া ক্যান্ডেল


def ema(v, n):
    out = [v[0]]
    for x in v[1:]:
        out.append(x * 2 / (n + 1) + out[-1] * (1 - 2 / (n + 1)))
    return out


def analyse(rows):
    high = [float(k[2]) for k in rows]
    low = [float(k[3]) for k in rows]
    close = [float(k[4]) for k in rows]
    fast, slow, base = ema(close, 9), ema(close, 21), ema(close, 50)

    diff = [close[i] - close[i - 1] for i in range(len(close) - 14, len(close))]
    up = sum(d for d in diff if d > 0)
    down = -sum(d for d in diff if d < 0)
    rsi = 100 * up / (up + down) if up + down else 50

    tr = [max(high[i] - low[i], abs(high[i] - close[i - 1]), abs(low[i] - close[i - 1]))
          for i in range(len(close) - 14, len(close))]
    atr = sum(tr) / 14

    recent = rows[-5:]
    volume = sum(float(k[5]) for k in recent)
    buy_pct = 100 * sum(float(k[9]) for k in recent) / volume if volume else 50

    price = close[-1]
    if fast[-1] > slow[-1] and price > base[-1]:
        trend = "আপট্রেন্ড"
    elif fast[-1] < slow[-1] and price < base[-1]:
        trend = "ডাউনট্রেন্ড"
    else:
        trend = "সাইডওয়ে"

    side = None
    if fast[-2] <= slow[-2] and fast[-1] > slow[-1] and price > base[-1] and 50 < rsi < 70 and buy_pct > 50:
        side = "BUY"
    if fast[-2] >= slow[-2] and fast[-1] < slow[-1] and price < base[-1] and 30 < rsi < 50 and buy_pct < 50:
        side = "SELL"

    sign = 1 if side == "BUY" else -1
    return {"price": price, "trend": trend, "rsi": rsi, "buy_pct": buy_pct, "side": side,
            "sl": price - sign * 1.5 * atr, "tp": price + sign * 3 * atr,
            "time": str(rows[-1][0])}


def send(text):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage"
    body = urllib.parse.urlencode({"chat_id": os.environ["CHAT_ID"], "text": text}).encode()
    urllib.request.urlopen(url, body, timeout=20)


def main():
    seen = set()
    if os.path.exists(LOG):
        with open(LOG) as f:
            seen = {(r[0], r[1], r[2]) for r in csv.reader(f) if r}
    report = []
    for symbol in SYMBOLS:
        for tf in TIMEFRAMES:
            a = analyse(candles(symbol, tf))
            report.append(f"{symbol} {tf}: {a['trend']}, বাই চাপ {a['buy_pct']:.0f}%, RSI {a['rsi']:.0f}")
            if a["side"] and (a["time"], symbol, tf) not in seen:
                send(f"{a['side']} {symbol} ({tf})\nদাম: {a['price']:.2f}\n"
                     f"স্টপ লস: {a['sl']:.2f}\nটেক প্রফিট: {a['tp']:.2f}\n"
                     f"ট্রেন্ড: {a['trend']}\nExness-এর দাম মিলিয়ে নিন। লাভের নিশ্চয়তা নেই।")
                with open(LOG, "a", newline="") as f:
                    csv.writer(f).writerow([a["time"], symbol, tf, a["side"], round(a["price"], 2),
                                            round(a["sl"], 2), round(a["tp"], 2)])
    if os.environ.get("MANUAL") == "true":  # হাতে চালালে পুরো রিপোর্ট
        send("বট চালু আছে\n" + "\n".join(report))


if __name__ == "__main__":
    main()
