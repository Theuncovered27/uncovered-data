# Uncovered data

Market and economic indicators for [uncoveredresearch.com](https://uncoveredresearch.com).

A GitHub Action runs `scripts/update.py` once a day. It collects public series from FRED (Federal Reserve Bank of St. Louis) and saves them to `data/markets.json`, which the website reads.

- To add or change an indicator, edit `SERIES` in `scripts/update.py`.
- To run an update now, open the Actions tab, choose "Update market data" and select "Run workflow".
- If a source is unavailable, the last good value is kept, and the website hides any figure that has become too old.
