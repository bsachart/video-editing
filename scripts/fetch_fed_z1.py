#!/usr/bin/env python3
"""Fetch official Federal Reserve Z.1 series from FRED and build self-describing Remotion props."""

from __future__ import annotations

import csv
import io
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
_CACHE: dict[str, dict[str, float]] = {}

SOURCE = {
    "publisher": "Citadel Securities",
    "date": "Dec 2026",
    "underlying_data": "Federal Reserve Z.1",
}


def fetch_fred(series_id: str) -> dict[str, float]:
    if series_id in _CACHE:
        return _CACHE[series_id]
    url = FRED_URL.format(series_id=series_id)
    text = subprocess.check_output(
        ["curl", "-fsSL", "--max-time", "20", url],
        text=True,
    )
    out: dict[str, float] = {}
    for row in csv.reader(io.StringIO(text)):
        if len(row) != 2 or row[0].startswith("DATE") or row[0].startswith("observation"):
            continue
        if row[1] in ("", "."):
            continue
        out[row[0]] = float(row[1])
    _CACHE[series_id] = out
    return out


def date_to_year_q(date_str: str) -> tuple[float, str]:
    year, month, _ = (int(x) for x in date_str.split("-"))
    quarter = (month - 1) // 3 + 1
    return year + (quarter - 1) * 0.25, f"{year}-Q{quarter}"


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path.relative_to(ROOT)}")


def build_diverging_bars(series_id: str, start_date: str) -> tuple[list[dict], list[str]]:
    """Build quarterly $B diverging bar items, highlighting the latest two quarters dynamically."""
    tx = fetch_fred(series_id)
    dates = sorted(d for d in tx if d >= start_date)
    bars: list[dict] = []
    labels: list[str] = []
    for i, d in enumerate(dates):
        x, label = date_to_year_q(d)
        quarter = label.split("-")[1]
        val_b = round(tx[d] / 1000.0, 1)
        role = "muted"
        value_label = None
        if i == len(dates) - 2:
            role = "ink"
            value_label = f"{quarter}: {'+' if val_b >= 0 else '−'}${abs(round(val_b))}B"
        elif i == len(dates) - 1:
            role = "accent"
            value_label = f"{quarter}: {'+' if val_b >= 0 else '−'}${abs(round(val_b))}B"
        bar: dict = {"x": x, "value": val_b, "role": role}
        if value_label:
            bar["valueLabel"] = value_label
        bars.append(bar)
        labels.append(label)
    return bars, labels


def build_foreign_share() -> None:
    row_eq = fetch_fred("BOGZ1LM263064105Q")
    all_eq = fetch_fred("BOGZ1LM893064105Q")
    dates = sorted(d for d in row_eq.keys() & all_eq.keys() if d >= "2000-01-01")
    points = []
    for d in dates:
        if all_eq[d] <= 0:
            continue
        x, _ = date_to_year_q(d)
        points.append({"x": x, "value": round((row_eq[d] / all_eq[d]) * 100.0, 2)})

    start, end = points[0], points[-1]
    delta = round(end["value"] - start["value"], 1)
    props = {
        "chartType": "line",
        "durationSec": 7,
        "render": {
            "still": "01-foreign-share.png",
            "video": "01-foreign-share.mp4",
        },
        "title": f"Foreign investors own {round(end['value'])}% of U.S. stocks",
        "subtitle": "Share of U.S. stock market, 2000–2026",
        "source": SOURCE,
        "format": {"suffix": "%"},
        "yMin": 0,
        "yMax": 20,
        "yTicks": [0, 5, 10, 15, 20],
        "xTicks": [2005, 2010, 2015, 2020, 2025],
        "callout": {
            "startLabel": f"2000: {start['value']:.1f}%",
            "deltaLabel": f"+{delta:.0f} pp",
        },
        "audioFile": "audio/01-foreign-share.wav",
        "series": [{"role": "ink", "points": points}],
    }
    write_json(ROOT / "projects/2026-12-citadel-foreign-ownership/props-share.json", props)
    print(f"  Foreign share: {start['value']}% -> {end['value']}%")


def build_foreign_purchases() -> None:
    bars, _ = build_diverging_bars("BOGZ1FU263064105Q", "2005-01-01")
    last4_sum = round(sum(b["value"] for b in bars[-4:]))
    props = {
        "chartType": "diverging_bar",
        "durationSec": 7,
        "render": {
            "still": "02-foreign-purchases.png",
        },
        "title": f"Foreign investors bought ${last4_sum}B of U.S. stocks in a year",
        "subtitle": "Quarterly net purchases, 2005–2026",
        "source": SOURCE,
        "format": {"prefix": "$", "suffix": "B"},
        "yMin": -300,
        "yMax": 500,
        "yTicks": [-200, 0, 200, 400],
        "xTicks": [2005, 2010, 2015, 2020, 2025],
        "band": {"lastN": 4, "label": f"Trailing 4Q: +${last4_sum}B"},
        "bars": bars,
    }
    write_json(ROOT / "projects/2026-12-citadel-foreign-ownership/props-purchases.json", props)
    print(f"  Foreign purchases: last4=+${last4_sum}B, latest={bars[-2]['value']}B, {bars[-1]['value']}B")


def build_household_cash() -> None:
    checkable = fetch_fred("CDCABSHNO")
    time_sav = fetch_fred("TSDABSHNO")
    mmf = fetch_fred("MMFSABSHNO")
    total_fa = fetch_fred("TFAABSHNO")
    dates = sorted(
        d for d in (checkable.keys() & time_sav.keys() & mmf.keys() & total_fa.keys())
        if d >= "1952-01-01"
    )
    points = []
    for d in dates:
        if total_fa[d] <= 0:
            continue
        x, _ = date_to_year_q(d)
        cash = checkable[d] + time_sav[d] + mmf[d]
        points.append({"x": x, "value": round((cash / total_fa[d]) * 100.0, 2)})

    peak = max(points, key=lambda p: p["value"])
    dotcom_low = min((p for p in points if 1998 <= p["x"] <= 2002), key=lambda p: p["value"])
    end = points[-1]
    props = {
        "chartType": "line",
        "durationSec": 7,
        "render": {
            "still": "04-household-cash.png",
            "video": "04-household-cash.mp4",
        },
        "title": f"U.S. household cash falls to {round(end['value'])}%, near a 70-year low",
        "subtitle": "Cash as a share of household financial assets, 1952–2026",
        "source": SOURCE,
        "format": {"suffix": "%"},
        "yMin": 0,
        "yMax": 28,
        "yTicks": [0, 5, 10, 15, 20, 25],
        "xTicks": [1960, 1970, 1980, 1990, 2000, 2010, 2020],
        "referenceLine": {"value": end["value"]},
        "annotations": [
            {"x": peak["x"], "value": peak["value"], "label": f"{int(peak['x'])} peak: {peak['value']:.1f}%"},
            {
                "x": dotcom_low["x"],
                "value": dotcom_low["value"],
                "label": f"Dot-com low: {dotcom_low['value']:.1f}%",
                "position": "below",
            },
        ],
        "audioFile": "audio/04-household-cash.wav",
        "series": [{"role": "ink", "points": points}],
    }
    write_json(ROOT / "projects/2026-12-citadel-household-cash/props.json", props)
    print(f"  Household cash: peak={peak['value']}%, latest={end['value']}%")


def build_household_equities_nw() -> None:
    eq = fetch_fred("BOGZ1LM153064475Q")
    nw = fetch_fred("TNWBSHNO")
    dates = sorted(d for d in (eq.keys() & nw.keys()) if d >= "1952-01-01")
    points = []
    for d in dates:
        if nw[d] <= 0:
            continue
        x, _ = date_to_year_q(d)
        points.append({"x": x, "value": round((eq[d] / nw[d]) * 100.0, 2)})

    dotcom = max((p for p in points if 1998 <= p["x"] <= 2002), key=lambda p: p["value"])
    end = points[-1]
    props = {
        "chartType": "line",
        "durationSec": 7,
        "render": {
            "still": "03-household-equities-nw.png",
            "video": "03-household-equities-nw.mp4",
        },
        "title": f"Stocks reach {round(end['value'])}% of U.S. household net worth",
        "subtitle": "Direct and indirect stock holdings, 1952–2026",
        "source": SOURCE,
        "format": {"suffix": "%"},
        "yMin": 0,
        "yMax": 42,
        "yTicks": [0, 10, 20, 30, 40],
        "xTicks": [1960, 1970, 1980, 1990, 2000, 2010, 2020],
        "annotations": [
            {"x": dotcom["x"], "value": dotcom["value"], "label": f"2000 peak: {dotcom['value']:.1f}%"}
        ],
        "audioFile": "audio/03-household-equities-nw.wav",
        "series": [{"role": "ink", "points": points}],
    }
    write_json(ROOT / "projects/2026-12-citadel-household-equities-nw/props.json", props)
    print(f"  Equities/NW: 2000 peak={dotcom['value']}%, latest={end['value']}%")


def build_etf_vs_mutual() -> None:
    etf = fetch_fred("BOGZ1LM563064100Q")
    mf = fetch_fred("BOGZ1LM653064100Q")
    all_eq = fetch_fred("BOGZ1LM893064105Q")
    dates = sorted(d for d in etf.keys() & mf.keys() & all_eq.keys() if d >= "1993-01-01")
    mf_pts, etf_pts = [], []
    for d in dates:
        if all_eq[d] <= 0:
            continue
        x, _ = date_to_year_q(d)
        mf_pts.append({"x": x, "value": round((mf[d] / all_eq[d]) * 100.0, 2)})
        etf_pts.append({"x": x, "value": round((etf[d] / all_eq[d]) * 100.0, 2)})

    gap = round(mf_pts[-1]["value"] - etf_pts[-1]["value"], 1)
    props = {
        "chartType": "line",
        "durationSec": 7,
        "render": {
            "still": "05-etf-vs-mutual.png",
        },
        "title": f"ETFs close to within {round(gap)} points of mutual funds",
        "subtitle": "Share of U.S. stocks held, 1993–2026",
        "source": SOURCE,
        "format": {"suffix": "%"},
        "yMin": 0,
        "yMax": 26,
        "yTicks": [0, 5, 10, 15, 20, 25],
        "xTicks": [1995, 2000, 2005, 2010, 2015, 2020, 2025],
        "callout": {"deltaLabel": f"{gap:.1f} pp gap"},
        "series": [
            {"name": "Mutual funds", "role": "ink", "points": mf_pts},
            {"name": "ETFs", "role": "accent", "points": etf_pts},
        ],
    }
    write_json(ROOT / "projects/2026-12-citadel-etf-vs-mutual/props.json", props)
    print(f"  ETF vs MF: MF={mf_pts[-1]['value']}%, ETF={etf_pts[-1]['value']}%, gap={gap} pp")


def build_net_issuance() -> None:
    bars, labels = build_diverging_bars("BOGZ1FU103164103Q", "2005-01-01")
    latest_q = labels[-1].split("-")[1]
    latest_abs = abs(round(bars[-1]["value"]))
    props = {
        "chartType": "diverging_bar",
        "durationSec": 7,
        "render": {
            "still": "06-net-issuance.png",
        },
        "title": f"U.S. companies bought back ${latest_abs}B net in {latest_q}",
        "subtitle": "Quarterly net stock issuance (negative = buybacks), 2005–2026",
        "source": SOURCE,
        "format": {"prefix": "$", "suffix": "B"},
        "yMin": -300,
        "yMax": 100,
        "yTicks": [-300, -200, -100, 0, 100],
        "xTicks": [2005, 2010, 2015, 2020, 2025],
        "bars": bars,
    }
    write_json(ROOT / "projects/2026-12-citadel-net-issuance/props.json", props)
    print(f"  Net issuance: latest={bars[-2]['value']}B, {bars[-1]['value']}B")


if __name__ == "__main__":
    build_foreign_share()
    build_foreign_purchases()
    build_household_cash()
    build_household_equities_nw()
    build_etf_vs_mutual()
    build_net_issuance()
