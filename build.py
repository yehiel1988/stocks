#!/usr/bin/env python3
"""Watchlist research dashboard. Usage: .venv/bin/python build.py [tickers.txt]
Reads tickers (one per line / comma separated), pulls data from Yahoo Finance, writes dashboard.html."""
import sys, json, re, datetime as dt, warnings
from concurrent.futures import ThreadPoolExecutor
warnings.filterwarnings("ignore")
import yfinance as yf, pandas as pd

path = sys.argv[1] if len(sys.argv) > 1 else "tickers.txt"
tickers = list(dict.fromkeys(t.upper() for t in re.split(r"[\s,;]+", open(path).read()) if t))

def num(x):
    try:
        x = float(x); return None if x != x else x
    except Exception: return None

def rsi(c, n=14):
    d = c.diff(); g = d.clip(lower=0).rolling(n).mean(); l = (-d.clip(upper=0)).rolling(n).mean()
    return 100 - 100 / (1 + g / l)

def fetch(sym):
    out = {"symbol": sym, "error": None}
    try:
        t = yf.Ticker(sym); i = t.info or {}
        g = lambda k: num(i.get(k))
        out.update(name=i.get("shortName") or sym, sector=i.get("sector"), industry=i.get("industry"),
            price=g("currentPrice") or g("regularMarketPrice"), prev=g("regularMarketPreviousClose"),
            mcap=g("marketCap"), ev=g("enterpriseValue"), pe=g("trailingPE"), fpe=g("forwardPE"), peg=g("pegRatio") or g("trailingPegRatio"),
            ps=g("priceToSalesTrailing12Months"), pb=g("priceToBook"), evebitda=g("enterpriseToEbitda"),
            rev=g("totalRevenue"), revg=g("revenueGrowth"), earng=g("earningsGrowth"), gm=g("grossMargins"), om=g("operatingMargins"),
            nm=g("profitMargins"), roe=g("returnOnEquity"), roa=g("returnOnAssets"), fcf=g("freeCashflow"), cash=g("totalCash"), debt=g("totalDebt"),
            de=g("debtToEquity"), cr=g("currentRatio"), beta=g("beta"), divy=g("dividendYield"), payout=g("payoutRatio"),
            hi52=g("fiftyTwoWeekHigh"), lo52=g("fiftyTwoWeekLow"), vol=g("volume"), avgvol=g("averageVolume"),
            short=g("shortPercentOfFloat"), shortratio=g("shortRatio"), inst=g("heldPercentInstitutions"), insd=g("heldPercentInsiders"),
            tgt=g("targetMeanPrice"), tgthi=g("targetHighPrice"), tgtlo=g("targetLowPrice"), nan=g("numberOfAnalystOpinions"),
            rec=i.get("recommendationKey"), recmean=g("recommendationMean"), eps=g("trailingEps"), feps=g("forwardEps"))
        # technicals
        h = t.history(period="1y", auto_adjust=True)
        if len(h) > 30:
            c = h["Close"]; p = c.iloc[-1]
            out["rsi"] = num(rsi(c).iloc[-1]); out["sma50"] = num(c.rolling(50).mean().iloc[-1]); out["sma200"] = num(c.rolling(200).mean().iloc[-1])
            out["ret1m"] = num(p / c.iloc[-22] - 1) if len(c) > 22 else None
            out["ret3m"] = num(p / c.iloc[-64] - 1) if len(c) > 64 else None
            out["ret1y"] = num(p / c.iloc[0] - 1)
            out["vol30"] = num(c.pct_change().tail(30).std() * (252 ** .5))
            out["spark"] = [round(float(x), 2) for x in c.tail(120)]
            if out["price"] is None: out["price"] = num(p)
            if out["prev"] is None: out["prev"] = num(c.iloc[-2])
        # earnings date
        try:
            cal = t.calendar or {}
            ed = cal.get("Earnings Date"); out["earnings"] = str(ed[0]) if ed else None
            out["exdiv"] = str(cal.get("Ex-Dividend Date") or "") or None
        except Exception: pass
        # insiders / holders / recs / news
        try:
            ins = t.insider_transactions
            out["insiders"] = [] if ins is None else [{"who": str(r.get("Insider", "")), "tx": str(r.get("Transaction") or r.get("Text") or ""), "shares": num(r.get("Shares")), "value": num(r.get("Value")), "date": str(r.get("Start Date"))[:10]} for _, r in ins.head(6).iterrows()]
        except Exception: out["insiders"] = []
        try:
            ih = t.institutional_holders
            out["holders"] = [] if ih is None else [{"name": str(r["Holder"]), "pct": num(r.get("pctHeld")), "chg": num(r.get("pctChange"))} for _, r in ih.head(5).iterrows()]
        except Exception: out["holders"] = []
        try:
            ud = t.upgrades_downgrades
            out["ratings"] = [] if ud is None else [{"date": str(idx)[:10], "firm": r["Firm"], "to": r["ToGrade"], "from": r["FromGrade"], "action": r["Action"]} for idx, r in ud.head(5).iterrows()]
        except Exception: out["ratings"] = []
        try:
            import urllib.request, xml.etree.ElementTree as ET
            req = urllib.request.Request(f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={sym}&region=US&lang=en-US", headers={"User-Agent": "Mozilla/5.0"})
            root = ET.fromstring(urllib.request.urlopen(req, timeout=15).read())
            out["news"] = [{"title": it.findtext("title"), "url": it.findtext("link"), "date": (it.findtext("pubDate") or "")[:16], "src": "Yahoo"} for it in root.iter("item")][:6]
        except Exception: out["news"] = []
    except Exception as e:
        out["error"] = str(e)[:120]
    return out

import os, time, random
os.makedirs("data", exist_ok=True)
cache = json.load(open("data/cache.json")) if os.path.exists("data/cache.json") else {}

def fetch_retry(sym):
    """Retry with backoff; fall back to the last good snapshot so a blocked/limited run never blanks the site."""
    for attempt in range(3):
        d = fetch(sym)
        if not d["error"] and d.get("price") is not None: d["stale"] = False; return d
        time.sleep(2 * (attempt + 1) + random.random())
    if sym in cache:
        d = dict(cache[sym]); d["stale"] = True; return d
    return d

with ThreadPoolExecutor(4) as ex: data = list(ex.map(fetch_retry, tickers))
fresh = sum(1 for d in data if not d.get("stale") and d.get("price") is not None)
if fresh < 0.5 * len(tickers) and os.path.exists("index.html"):
    print(f"only {fresh}/{len(tickers)} fresh (likely rate-limited) - keeping previous index.html"); sys.exit(0)
json.dump({d["symbol"]: d for d in data}, open("data/cache.json", "w"))
import os
sites = json.load(open('sites.json')) if os.path.exists('sites.json') else {}
for d in data:
    s = sites.get(d['symbol']) or {}
    d['fv'] = s.get('finviz'); d['tv'] = s.get('tv')
# market tape
TAPE_SYMS = [("SPY","S&P 500"),("QQQ","Nasdaq 100"),("IWM","Russell 2000"),("^VIX","VIX"),("^TNX","US 10Y"),("GC=F","Gold"),("CL=F","WTI Oil"),("BTC-USD","Bitcoin"),("DX-Y.NYB","USD Index")]
tape = []
for s, n in TAPE_SYMS:
    try:
        c = yf.Ticker(s).history(period="5d")["Close"].dropna()
        tape.append({"s": s, "n": n, "p": float(c.iloc[-1]), "c": float(c.iloc[-1] / c.iloc[-2] - 1)})
    except Exception: pass
if len(tape) < 5 and os.path.exists('data/tape.json'): tape = json.load(open('data/tape.json'))
elif tape: json.dump(tape, open('data/tape.json', 'w'))
port = [t.upper() for t in re.split(r"[\s,;]+", open("portfolio.txt").read()) if t] if os.path.exists("portfolio.txt") else []
ts = dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
html = open("template.html", encoding="utf-8").read().replace("__DATA__", json.dumps(data)).replace("__TAPE__", json.dumps(tape)).replace("__PORT__", json.dumps(port)).replace("__TS__", ts)
open("index.html", "w", encoding="utf-8").write(html)
print(f"{len(data)} tickers, {sum(1 for d in data if d['error'])} errors -> index.html")
