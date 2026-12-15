# stocks · IRONSTOCK Research Desk

One research desk for a core portfolio (`portfolio.txt`) and a full Yahoo Finance watchlist (`tickers.txt`).

**Live site:** https://yehiel1988.github.io/stocks/

- **Desk**: portfolio snapshot, Active / Iron signals, score bars, stops, desk radar.
- **Watchlist**: sortable table, preset screens, one search box across tickers, news, insiders, analysts and institutions.
- **Sectors**: heatmap. **Events**: earnings calendar, insider flow, news flow.
- Optional live quotes: paste a free Finnhub key under "⚙ Live" (stored only in your browser).

Sources: Yahoo Finance, Finviz, TradingView (unofficial endpoints, may break). Signals are rule-based heuristics, not investment advice.

## Refresh
```
./run.sh        # fetch data, rebuild index.html
git add -A && git commit -m "refresh" && git push
```
