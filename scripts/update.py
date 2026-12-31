"""Collect market and economic indicators for uncoveredresearch.com.

Runs once a day on GitHub Actions. Reads public series from FRED
(Federal Reserve Bank of St. Louis) and writes data/markets.json, which
the website reads in the visitor's browser.

Uses the official FRED API with the key stored in the GitHub secret FRED_API_KEY
(the public CSV download is used only if no key is set). To add an indicator,
add one entry to SERIES. If a source cannot be reached, the last good value is kept.
"""
import csv, io, json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "markets.json")
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="

# key: (FRED series id, label, unit, frequency, transform, source)
# unit: "pct" = per cent, "idx" = index level, "usd" = US dollars, "fx" = exchange rate
# transform: None = latest value, "yoy" = change on the same month a year earlier (%)
SERIES = {
    # Markets at a glance (home page)
    "us10y":   ("DGS10",       "US 10-year Treasury yield",        "pct", "daily",   None,  "Federal Reserve"),
    "fed_hi":  ("DFEDTARU",    "Federal funds target, upper",      "pct", "daily",   None,  "Federal Reserve"),
    "fed_lo":  ("DFEDTARL",    "Federal funds target, lower",      "pct", "daily",   None,  "Federal Reserve"),
    "usd":     ("DTWEXBGS",    "US dollar index (broad)",          "idx", "daily",   None,  "Federal Reserve"),
    "brent":   ("DCOILBRENTEU","Brent crude oil",                  "usd", "daily",   None,  "US Energy Information Administration"),
    "copper":  ("PCOPPUSDM",   "Copper",                           "usd", "monthly", None,  "International Monetary Fund"),
    "vix":     ("VIXCLS",      "Market volatility (VIX)",          "idx", "daily",   None,  "Cboe"),
    # Company-level indicators (report pages)
    "cadusd":  ("DEXCAUS",     "Canadian dollars per US dollar",   "fx",  "daily",   None,  "Federal Reserve"),
    "us_ip":   ("INDPRO",      "US industrial production",         "pct", "monthly", "yoy", "Federal Reserve"),
    "steel":   ("WPU101",      "US iron and steel prices",         "pct", "monthly", "yoy", "US Bureau of Labor Statistics"),
}


API = "https://api.stlouisfed.org/fred/series/observations"
KEY = os.environ.get("FRED_API_KEY", "").strip()


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "uncovered-data/1.1 (+https://uncoveredresearch.com)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8")


def fetch(series_id):
    """Return [(date, value), ...] oldest first. Uses the official FRED API when a key is set."""
    last = None
    for attempt in range(2):
        try:
            rows = []
            if KEY:
                q = urllib.parse.urlencode({"series_id": series_id, "api_key": KEY, "file_type": "json",
                                            "sort_order": "desc", "limit": 450})
                data = json.loads(_get(f"{API}?{q}"))
                for o in data.get("observations", []):
                    try:
                        rows.append((o["date"], float(o["value"])))
                    except (ValueError, KeyError):
                        continue  # missing value, shown as "."
                rows.reverse()
            else:
                for row in csv.reader(io.StringIO(_get(FRED + series_id))):
                    if len(row) < 2 or row[0] in ("DATE", "observation_date"):
                        continue
                    try:
                        rows.append((row[0], float(row[1])))
                    except ValueError:
                        continue
            if rows:
                return rows
            last = "no observations returned"
        except Exception as e:  # network or parsing problem: retry once
            last = e
            time.sleep(3)
    raise RuntimeError(f"{series_id}: {last}")


def yoy(rows):
    date, value = rows[-1]
    y, m = date[:4], date[5:7]
    target = f"{int(y) - 1}-{m}"
    for d, v in reversed(rows):
        if d.startswith(target) and v:
            return date, (value / v - 1) * 100
    raise RuntimeError("no value a year earlier")


def main():
    try:
        with open(OUT) as f:
            old = json.load(f).get("series", {})
    except (OSError, ValueError):
        old = {}
    out, failed = {}, []
    for key, (sid, label, unit, freq, transform, source) in SERIES.items():
        try:
            rows = fetch(sid)
            date, value = yoy(rows) if transform == "yoy" else rows[-1]
            out[key] = {"label": label, "value": round(value, 4), "date": date, "unit": unit,
                        "freq": freq, "change": transform, "source": source, "id": sid}
        except Exception as e:
            failed.append(f"{key}: {e}")
            if key in old:
                out[key] = old[key]  # keep the last good value; the site hides it once it is too old
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump({"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "series": out}, f, indent=1)
    print(f"{'FRED API' if KEY else 'public CSV'}: {len(out) - len(failed)} updated, {len(failed)} failed")
    for line in failed:
        print("  failed", line)
    if len(failed) == len(SERIES):
        sys.exit(1)  # nothing updated: mark the run as failed so it shows up red


if __name__ == "__main__":
    main()
