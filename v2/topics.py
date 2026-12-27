"""Topic picture of every creator on every planning day, from the last 100 titles and tags posted before that day. Nothing after it is read.
Usage: python -m v2.topics words   then   case   then   build"""
import re
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import scipy.sparse as sp

from app.audience import _RE as AGE_RE
from app.niches import NAMES, RE
from pipeline.config import TEST
from pipeline.india import INDIA
from .score import DATA, load

DIM, LAST_N, PARTS, MIN_CREATORS = 64, 100, 64, 40
OUT = DATA / "v2"
TOKEN = re.compile(r"[a-z][a-z']{2,}")
ORG = re.compile(r"\bofficial\b|press conference|\bLIVE:|full episode|webinar|customer|keynote|\bour (?:products?|team|company)\b|episode \d", re.I)
RISKY = re.compile(r"\bvap(?:e|ing|es)\b|\bweed\b|cannabis|marijuana|casino|\bslots?\b (?:machine|win)|betting|gambl|poker|\bnsfw\b|\bsexy\b|\bsex\b|onlyfans|lingerie|\bthong\b|bikini", re.I)
EXTRA = [*AGE_RE, "india_talk", "org", "short", "risky"]
GEN = None


def tokens(t):
    return [w.strip("'") for w in TOKEN.findall(t.lower())]


def _read(k, cols=("ch", "date", "title", "tags", "dur", "cat")):
    p = pq.read_table(OUT / "parts" / f"{k}.parquet", columns=list(cols), filters=[("ch", "in", GEN)]).to_pandas()
    p["day"] = p.date.to_numpy().astype("datetime64[D]").astype(int)
    return p.sort_values(["ch", "day"], kind="stable", ignore_index=True)


def _count(k):
    """In how many creators' past titles does each word appear? Words few creators use may be names, so they are never kept."""
    from collections import Counter
    p, df, docs = _read(k), Counter(), []
    p = p[p.date < TEST.isoformat()]
    for ch, g in p.groupby("ch"):
        c = Counter(w for t, s in zip(g.title.tail(200), g.tags.tail(200)) for w in {*tokens(t or ""), *tokens(s or "")})
        df.update(c.keys())
        docs.append(c)
    return df, docs


def _case(k):
    """How often each word is capitalised inside titles that are mostly small letters. Names nearly always are; ordinary words are not."""
    from collections import Counter
    seen, big = Counter(), Counter()
    for t in pq.read_table(OUT / "parts" / f"{k}.parquet", columns=["title"]).column("title").to_pylist():
        w = re.findall(r"[A-Za-z][A-Za-z']{2,}", t or "")[1:]
        if len(w) >= 4 and sum(x[0].islower() for x in w) >= .6 * len(w):
            w = [x for x in w if not x.isupper()]
            seen.update(x.lower() for x in w)
            big.update(x.lower() for x in w if x[0].isupper())
    return seen, big


def case():
    from collections import Counter
    a, b = Counter(), Counter()
    with get_context("fork").Pool(8) as pool:
        for x, y in pool.imap(_case, range(PARTS)):
            a += x
            b += y
    v = np.load(OUT / "words.npz")["vocab"]
    np.savez(OUT / "case.npz", seen=np.array([a[w] for w in v]), big=np.array([b[w] for w in v]))


def words():
    from collections import Counter
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
    df, docs = Counter(), []
    with get_context("fork").Pool(8) as pool:
        for a, b in pool.imap(_count, range(PARTS)):
            df.update(a)
            docs += b
    vocab = sorted(w for w, n in df.items() if MIN_CREATORS <= n <= .5 * len(docs) and w not in ENGLISH_STOP_WORDS)
    at = {w: i for i, w in enumerate(vocab)}
    idf = np.log(len(docs) / np.array([df[w] for w in vocab]))
    X = sp.lil_matrix((len(docs), len(vocab)))
    for i, c in enumerate(docs):
        for w, n in c.items():
            if w in at:
                X[i, at[w]] = (1 + np.log(n)) * idf[at[w]]
    X = X.tocsr()
    X = sp.diags(1 / np.maximum(np.sqrt(X.multiply(X).sum(1)).A1, 1e-9)) @ X
    s = TruncatedSVD(DIM, random_state=0).fit(X)
    np.savez(OUT / "words.npz", vocab=np.array(vocab), idf=idf, comp=s.components_.astype("f4"), sv=s.singular_values_)
    print(len(docs), "creators", len(vocab), "words, variance kept", round(s.explained_variance_ratio_.sum(), 3))


def _build(k):
    z = np.load(OUT / "words.npz")
    at, W = {w: i for i, w in enumerate(z["vocab"])}, z["comp"].T * z["idf"][:, None]
    p, rows = _read(k), []
    for ch, g in p.groupby("ch"):
        cuts, T = ASKS[ch], g.title.fillna("").tolist()
        day = g.day.to_numpy()
        lo, hi = max(0, np.searchsorted(day, min(cuts), "left") - LAST_N), np.searchsorted(day, max(cuts), "left")
        T, tags, day, dur = T[lo:hi], g.tags.fillna("").tolist()[lo:hi], day[lo:hi], g.dur.to_numpy()[lo:hi]
        if not T:
            continue
        hit = np.array([[bool(r.search(t)) for r in RE.values()] + [bool(r.search(t)) for r in AGE_RE.values()] + [bool(re.search(INDIA, t)), bool(ORG.search(t)), d < 90, bool(RISKY.search(t))] for t, d in zip(T, dur)], "f4")
        n_known = hit[:, :len(NAMES)].sum(1, keepdims=True)
        hit[:, :len(NAMES)] /= np.maximum(n_known, 1)        # a title about two things counts half for each
        E = np.zeros((len(T), DIM), "f4")
        for i, (t, s) in enumerate(zip(T, tags)):
            ids = [at[w] for w in {*tokens(t), *tokens(s)} if w in at]
            if ids:
                v = W[ids].sum(0)
                E[i] = v / np.sqrt((z["idf"][ids] ** 2).sum())
        c = np.vstack([np.zeros(hit.shape[1] + DIM), np.cumsum(np.hstack([hit, E]), 0)])
        for q in cuts:
            j = np.searchsorted(day, q, "left")
            i = max(0, j - LAST_N)
            if j - i >= 10:
                rows.append((ch, q, j - i, *((c[j] - c[i]) / (j - i))))
    return pd.DataFrame(rows, columns=["ch", "cut", "n", *NAMES, *EXTRA, *(f"v{i}" for i in range(DIM))])


ASKS = None


def setup():
    global ASKS, GEN
    d = pd.concat([load("plans")[["ch", "cut"]], load("plans_tune")[["ch", "cut"]]]).drop_duplicates()
    ASKS = {c: sorted(g.cut.astype(int)) for c, g in d.groupby("ch")}
    GEN = list(ASKS)


def build():
    with get_context("fork").Pool(8) as pool:
        d = pd.concat(pool.imap(_build, range(PARTS)), ignore_index=True)
    d.astype({c: "f4" for c in d.columns[3:]}).to_parquet(OUT / "topics.parquet", index=False)
    print(d.shape, d.ch.nunique(), "no niche word at all:", round(float((d[NAMES].sum(1) == 0).mean()), 4), "titles we can place:", round(float(d[NAMES].sum(1).mean()), 3))


if __name__ == "__main__":
    setup()
    for step in sys.argv[1:]:
        globals()[step]()
