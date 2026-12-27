"""Writes the live site's data: aliases, topic labels, forecasts and rounded views only. No names, titles, channel IDs or exact dates."""
import json

import numpy as np
import pandas as pd

from app.audience import labels

from .agents import COLS, fit
from .audit import audit
from .config import DATA, ROOT, TEST
from .features import day_number
from .pool import DATES
from .trends import AREAS

OUT = DATA / "v1_site"          # version 1's site data; the live app now ships v2/pool.py's


def rounded(x, digits):
    """1234567 -> 1230000 for 3 digits, so a figure cannot be used to look a creator up."""
    return float(f"{x:.{digits}g}")


def scout(tab):
    """Trend Scout's topic for each area and planning week, using only what was known that week."""
    f = tab.assign(f=tab[COLS].to_numpy() @ fit(tab, day_number(TEST)))
    out = {}
    for day in DATES:
        g = f[f.t == f.t[f.t <= day].max()].set_index("topic").f
        out[day] = {area: g.reindex(topics).idxmax() for area, topics in AREAS.items()}
    return out


def main():
    m, o, L = pd.read_pickle(DATA / "model.pkl"), pd.read_parquet(DATA / "pool.parquet").set_index("ch").alias, labels()
    d = pd.read_parquet(DATA / "plans.parquet")
    d = d[d.cut.isin(DATES) & d.ch.isin(o.index) & d.subs.notna()].sort_values(["cut", "ch"]).reset_index(drop=True)
    p = m.predict(d)
    w = pd.read_parquet(DATA / "weekly.parquet")
    w = w[w.ch.isin(o.index)].sort_values(["ch", "week"])
    days = w.week.to_numpy().astype("datetime64[D]").astype(int) if w.week.dtype.kind in "OM" else w.week.to_numpy()
    series = {ch: (days[i], w.subs.to_numpy()[i], w["views"].to_numpy()[i]) for ch, i in w.groupby("ch").indices.items()}
    tips, weeks = scout(pd.read_parquet(DATA / "trends.parquet")), []
    for day in DATES:
        rows = []
        for i in d.index[d.cut == day]:
            r, a = d.loc[i], o[d.ch[i]]
            usual = rounded(np.exp(r.base), 3)
            rows.append({"id": a, "usual": usual, "mid": round(float(p.mid[i]), 4), "mean": round(float(p["mean"][i]), 4),
                         "width": round(float(p.hi[i] - p.lo[i]) / 2, 4), "price": max(2000, round(.5 * usual)), "subs": rounded(np.exp(r.subs), 2),
                         "topic": L[a]["topic"], "flag": L[a]["flag"], "signs": L[a]["signs"], "jump": bool(audit(series.get(r.ch), day)["flag"]),
                         "real": rounded(np.exp(r.base + r.y), 2)})
        weeks.append({"day": day, "scout": tips[day], "creators": sorted(rows, key=lambda x: x["id"])})
    OUT.mkdir(exist_ok=True)
    (OUT / "demo.json").write_text(json.dumps(weeks, separators=(",", ":")))
    np.savez_compressed(OUT / "noise.npz", miss=m.noise_[0], weight=m.noise_[1])
    print([(w["day"], len(w["creators"]), sum(c["jump"] for c in w["creators"]), w["scout"]) for w in weeks])


if __name__ == "__main__":
    main()
