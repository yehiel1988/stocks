#!/usr/bin/env python3
"""Pulls per-ticker data from Finviz (snapshot, insiders, news) and TradingView (technical ratings) -> sites.json"""
import re, json, sys, time, html, urllib.request, urllib.parse, urllib.error
from concurrent.futures import ThreadPoolExecutor
import random, os
UAS = ["Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
       "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
       "Mozilla/5.0 (X11; Linux x86_64; rv:125.0) Gecko/20100101 Firefox/125.0"]
UA = UAS[0]
tickers = list(dict.fromkeys(t.upper() for t in re.split(r"[\s,;]+", open(sys.argv[1] if len(sys.argv) > 1 else "tickers.txt").read()) if t))
clean = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s)).strip()

def get(url, data=None, headers=None):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": random.choice(UAS), "Accept-Language": "en-US,en;q=0.9", **(headers or {})})
            return urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as e:
            if e.code in (403, 429, 503) and attempt < 3: time.sleep(4 * (attempt + 1) + random.random() * 3); continue
            raise
        except Exception:
            if attempt < 3: time.sleep(2 * (attempt + 1)); continue
            raise

def finviz(sym):
    if "." in sym: return {"sym": sym, "skip": "non-US"}
    try:
        time.sleep(0.8 + random.random() * 0.8)
        h = get(f"https://finviz.com/quote.ashx?t={urllib.parse.quote(sym)}&p=d")
        snap = {}
        t = h[h.find("snapshot-table2"):]; cut = t.find("fv-insider"); t = t[:cut] if cut > 0 else t[:200000]
        labs = re.findall(r'snapshot-td-label">(.*?)</div></td>', t, re.S)
        vals = re.findall(r'snapshot-td-content">(.*?)</div></td>', t, re.S)
        for lab, val in zip(labs, vals): snap[clean(lab)] = clean(val)
        ins = []
        for row in re.findall(r'<tr class="fv-insider-row[^>]*>(.*?)</tr>', h, re.S)[:8]:
            c = [clean(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            if len(c) >= 7: ins.append({"who": c[0], "role": c[1], "date": c[2], "tx": c[3], "price": c[4], "shares": c[5], "value": c[6]})
        news = []
        nt = h[h.find("news-table"):]
        for row in re.findall(r"<tr[^>]*data-news-row[^>]*>(.*?)</tr>", nt, re.S)[:8]:
            m = re.search(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', row, re.S); d = re.search(r"<td[^>]*>(.*?)</td>", row, re.S)
            src = re.search(r"news-link-right.*?<span[^>]*>(.*?)</span>", row, re.S)
            if m: news.append({"title": clean(m.group(2)), "url": m.group(1), "date": clean(d.group(1)) if d else "", "src": clean(src.group(1)) if src else "Finviz"})
        return {"sym": sym, "snap": snap, "insiders": ins, "news": news}
    except Exception as e:
        return {"sym": sym, "error": str(e)[:80]}

COLS = ["Recommend.All", "Recommend.MA", "Recommend.Other", "RSI", "MACD.macd", "MACD.signal", "ADX", "Stoch.K", "CCI20", "Perf.W", "Perf.1M", "Perf.3M", "Perf.6M", "Perf.YTD", "Perf.Y", "Volatility.D", "SMA20", "SMA50", "SMA200", "price_52_week_high", "price_52_week_low", "close", "exchange", "name", "description", "sector", "industry"]
MARKETS = {"": "america", "TA": "israel", "L": "uk"}
def tradingview():
    out = {}
    groups = {}
    for s in tickers:
        base, _, suf = s.partition("."); groups.setdefault(MARKETS.get(suf, "america"), []).append((s, base))
    for mkt, items in groups.items():
        names = [b for _, b in items]
        body = json.dumps({"filter": [{"left": "name", "operation": "in_range", "right": names}], "columns": COLS, "range": [0, 1000]}).encode()
        try:
            r = json.loads(get(f"https://scanner.tradingview.com/{mkt}/scan", body, {"Content-Type": "application/json"}))
        except Exception as e:
            print("TV", mkt, e); continue
        for row in r.get("data", []):
            ex, nm = row["s"].split(":"); d = dict(zip(COLS, row["d"]))
            for s, b in items:
                if b == nm and (s not in out or ex in ("NASDAQ", "NYSE", "TASE", "LSE")): out[s] = {**d, "tv": row["s"]}
    return out

tv = tradingview()
with ThreadPoolExecutor(2) as ex: fv = {r["sym"]: r for r in ex.map(finviz, tickers)}
prevs = json.load(open("sites.json")) if os.path.exists("sites.json") else {}
res = {}
for s_ in tickers:
    f_, t_ = fv.get(s_), tv.get(s_)
    p_ = prevs.get(s_) or {}
    if not (f_ and (f_.get("snap") or f_.get("skip"))) and p_.get("finviz") and p_["finviz"].get("snap"): f_ = p_["finviz"]   # keep last good
    if not t_ and p_.get("tv"): t_ = p_["tv"]
    res[s_] = {"finviz": f_, "tv": t_}
json.dump(res, open("sites.json", "w"))
print(f"finviz ok {sum(1 for v in fv.values() if v.get('snap'))}/{len(tickers)}, tradingview ok {len(tv)}/{len(tickers)}")
