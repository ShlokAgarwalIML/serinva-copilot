"""Test 2: our frozen model against a language model (Gemini Flash, free tier) on 300 paid posts from locked creators.

SECOND LOOK: these creators were first opened on 26 Dec 2026 for results/pass_marks.md. Nothing is tuned here, and the result is
published whatever it is. We claim a win only if the 95% interval of the difference is wholly on our side.
Gemini gets every fact the model gets, plus the last 20 posts behind them. It gets no names, titles or dates.

  python3 scripts/test2_llm_baseline.py sheet    build the questions and print one (no key needed)
  python3 scripts/test2_llm_baseline.py          ask Gemini (resumes if stopped), then score
Needs GEMINI_API_KEY in .env. The free tier lets Google use what we send to improve its products; we send only numbers."""
import hashlib
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.config import DATA                         # noqa: E402
from pipeline.evaluate import interval                   # noqa: E402
from pipeline.features import FEATURES, KINDS, split     # noqa: E402

MODEL = "gemini-3.8-flash"
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
N, BATCH, SEED = 300, 30, 2027      # the free tier allows 20 requests a day; posts 0 to 59 were asked 10 at a time, the rest 30 at a time
GAP, MINUTE = 15, 65                # seconds between requests (5 a minute allowed), and the wait after a per-minute limit
FROZEN = {"data/model.pkl": "6b98deeb6f91eccf", "app/planner.py": "8feedd19ae422627"}
ANSWERS, SHEET, BAD, RAW = DATA / "test2_answers.parquet", DATA / "test2_sheet.json", DATA / "test2_unparsed.txt", ROOT / "results" / "test2_gemini_raw.jsonl"
DAYS = "Sunday Monday Tuesday Wednesday Thursday Friday Saturday".split()

PROMPT = """You forecast YouTube views. Each numbered post below is a paid (sponsored) video that will go live after the planning day.
You see only what was known on the planning day. "Usual" is the creator's median views over their last 20 posts, and "times usual" means views divided by usual. Averages are geometric.
For each post give three numbers in times usual:
- mid: your best single forecast, as likely to be too high as too low
- low and high: a range you expect to contain the real result 80% of the time, with 10% below low and 10% above high
Consider each post on its own. Return every id exactly once.

"""
SCHEMA = {"type": "object", "required": ["forecasts"], "properties": {"forecasts": {"type": "array", "items": {
    "type": "object", "required": ["id", "low", "mid", "high"],
    "properties": {"id": {"type": "integer"}, "low": {"type": "number"}, "mid": {"type": "number"}, "high": {"type": "number"}}}}}}

T, NUM, PCT = (lambda v: f"{math.exp(v):.2f}x"), (lambda v: f"{v:.3g}"), (lambda v: f"{100 * (math.exp(v) - 1):+.1f}%")
FACTS = {   # one line per model input, so nothing the model sees is missing here
    "base": ("usual views", lambda v: f"{math.exp(v):,.0f}"), "last": ("last post", T), "last3": ("average of last 3 posts", T), "last5": ("average of last 5 posts", T),
    "spread": ("spread of log views over last 20", NUM), "drift": ("last 10 posts against the 10 before", T), "top": ("one post in ten gets at least", T),
    "low": ("one post in ten gets at most", T), "days_since": ("days since last post", NUM), "days_for_10": ("days taken by last 10 posts", NUM),
    "ahead": ("days from planning day to this post", NUM), "month": ("month it goes live", NUM), "cat": ("category", str), "kind": ("format", str),
    "paid": ("paid post", lambda v: "yes" if v else "no"), "kind_lift": ("past posts in this format, shrunk towards 1x", T), "kind_n": ("how many of those", NUM),
    "paid_lift": ("past paid posts, shrunk towards 1x", T), "paid_n": ("how many of those", NUM), "half_life": ("recent posts, newest weighted most", T),
    "long": ("median of last 80 posts", T), "gap_days": ("average days between posts", NUM), "known": ("past posts known", NUM),
    "ad_load": ("share of last 20 that were paid", NUM), "ads_since": ("posts since last paid post, 99 = none in 20", NUM), "ad_last": ("last paid post", T),
    "ad_half_life": ("recent paid posts, newest weighted most", T), "ad_gap": ("paid against unpaid, last 20", T), "weekday": ("day it goes live", str),
    "kind_share": ("share of last 20 in this format", NUM), "subs": ("followers", lambda v: f"{math.exp(v):,.0f}"), "subs_4w": ("follower growth, 4 weeks", PCT),
    "subs_12w": ("follower growth, 12 weeks", PCT), "watch": ("weekly channel views per follower", lambda v: f"{math.exp(v):.3f}"),
    "watch_trend": ("weekly views, last 4 weeks against last 12", T), "base_per_sub": ("usual views per follower", lambda v: f"{math.exp(v):.3f}")}
assert list(FACTS) == FEATURES


def check_frozen():
    for f, want in FROZEN.items():
        got = hashlib.sha256((ROOT / f).read_bytes()).hexdigest()[:16]
        if got != want:
            sys.exit(f"{f} has changed since the freeze ({got}, expected {want}). Stopping.")


def describe(r, history, cats):
    r = dict(r) | {"cat": cats[int(r["cat"])], "kind": KINDS[int(r["kind"])], "weekday": DAYS[int(r["weekday"])]}
    known = lambda v: isinstance(v, str) or not math.isnan(v)
    return "; ".join(f"{name}: {show(r[k]) if known(r[k]) else 'unknown'}" for k, (name, show) in FACTS.items()) + \
        f"; last {len(history)} posts, oldest first, * = paid: " + " ".join(history)


def sheet():
    import pyarrow.parquet as pq
    check_frozen()
    s = split(pd.read_parquet(DATA / "rows.parquet"))["locked"]
    s = s[s.paid > 0].sample(frac=1, random_state=SEED).drop_duplicates("ch").head(N).reset_index(drop=True)
    p = pd.read_pickle(DATA / "model.pkl").predict(s)
    posts = pq.read_table(DATA / "posts.parquet", columns=["ch", "date", "views", "paid"], filters=[("ch", "in", s.ch.tolist())]).to_pandas()
    posts["day"] = posts.date.to_numpy().astype("datetime64[D]").astype(int)
    cats, by, lines = pd.read_parquet(DATA / "cats.parquet")["cat"], dict(list(posts.groupby("ch"))), []
    for r in s.to_dict("records"):
        h = by[r["ch"]]
        h = h[h.day <= r["cut"]].sort_values("day", kind="stable").tail(20)
        lines.append(describe(r, [f"{v / math.exp(r['base']):.2f}{'*' if a else ''}" for v, a in zip(h.views, h.paid)], cats))
    SHEET.write_text(json.dumps(lines))
    s[["ch", "y"]].assign(lo=p.lo, mid=p.mid, hi=p.hi).to_parquet(ANSWERS)
    return lines


def prompt(lines, ids):
    return PROMPT + "\n".join(f"{i}. {lines[i]}" for i in ids)


def texts(x):
    """Every text the model wrote, in order, leaving out its private thoughts."""
    if isinstance(x, list):
        return [t for v in x for t in texts(v)]
    if not isinstance(x, dict) or x.get("type") in ("thought", "user_input"):
        return []
    return [x["text"]] if isinstance(x.get("text"), str) else [t for v in x.values() for t in texts(v)]


def parse(text, ids):
    """{id: [low, mid, high]}; raises if an id is missing or a range makes no sense."""
    rows = json.loads(text)["forecasts"]
    out = {int(r["id"]): [float(r[k]) for k in ("low", "mid", "high")] for r in rows}
    if sorted(out) != sorted(ids) or len(rows) != len(ids):
        raise ValueError("ids do not match")
    if any(not (0 < a <= b <= c < math.inf) for a, b, c in out.values()):
        raise ValueError("a range is not low <= mid <= high")
    return out


def key():
    """Read fresh from .env every time; a key left over in the shell is ignored."""
    env = ROOT / ".env"
    for line in env.read_text().splitlines() if env.exists() else []:
        k, _, v = line.removeprefix("export ").partition("=")
        if k.strip() == "GEMINI_API_KEY" and v.strip().strip("'\""):
            return v.strip().strip("'\"")
    sys.exit("Put GEMINI_API_KEY=... in the project's .env file first.")


def call(text, secret):
    body = {"model": MODEL, "input": text, "store": False, "response_format": {"type": "text", "mime_type": "application/json", "schema": SCHEMA}}
    q = urllib.request.Request(URL, json.dumps(body).encode(), {"x-goog-api-key": secret, "Content-Type": "application/json", "Api-Revision": "2026-05-20"})
    with urllib.request.urlopen(q, timeout=900) as r:
        x = json.load(r)
    if x.get("model", MODEL).removeprefix("models/") != MODEL:
        sys.exit(f"The answer came from {x['model']}, not {MODEL}. Not saved: models are never mixed.")
    return "".join(texts(x))


def temporary(code, why):
    """Worth one more try? Only a per-minute limit or a server fault. A daily limit, "limit: 0" or anything unclear is not."""
    why = why.lower().replace("_", " ")
    daily = "per day" in why or "perday" in why or re.search(r"limit: 0\b", why)
    return code in (500, 502, 503, 504) or code == 429 and not daily and ("per minute" in why or "perminute" in why)


def ask(lines, ids, send):
    for last in (False, True):
        try:
            text = send(prompt(lines, ids))
            break
        except urllib.error.HTTPError as e:
            why = e.read().decode(errors="replace")
            if last or not temporary(e.code, why):
                raise RuntimeError(f"Gemini refused the request ({e.code}): {why[:600]}") from None
            print(f"posts {ids[0]} to {ids[-1]}: HTTP {e.code}, waiting {MINUTE}s for one more try", flush=True)
            time.sleep(MINUTE)
        except OSError as e:
            raise RuntimeError(f"No answer from Gemini: {e!r}") from None
    try:
        return parse(text, ids)
    except (ValueError, KeyError, TypeError) as e:
        BAD.write_text(text)
        raise RuntimeError(f"posts {ids[0]} to {ids[-1]} did not parse ({e!r}); the reply is kept in {BAD.name}") from None


def run(lines):
    tag = hashlib.sha256((MODEL + prompt(lines, range(len(lines)))).encode()).hexdigest()[:16]
    done = {}
    for x in map(json.loads, RAW.read_text().splitlines() if RAW.exists() else []):
        if x["questions"] != tag:
            sys.exit(f"{RAW.name} answers different questions. Keep that file; do not mix the two runs.")
        done |= {int(k): v for k, v in x["forecasts"].items()}
    left = [i for i in range(len(lines)) if i not in done]
    todo = [left[i:i + BATCH] for i in range(0, len(left), BATCH)]
    secret = key() if todo else None
    with open(RAW, "a") as f:
        for i, ids in enumerate(todo):         # one at a time, and the first problem stops the run so no request is wasted
            if i:
                time.sleep(GAP)
            try:
                got = ask(lines, ids, lambda t: call(t, secret))
            except RuntimeError as e:
                sys.exit(f"{len(done)} of {len(lines)} answered and saved. Run this again later. {e}")
            f.write(json.dumps({"model": MODEL, "questions": tag, "forecasts": got}) + "\n")
            f.flush()
            os.fsync(f.fileno())
            done |= got
            print(f"batch {i + 1} of {len(todo)}: {len(got)} of {len(ids)} parsed and saved, {len(done)} of {len(lines)} in all", flush=True)
    return done


def score(a, done):
    g = np.log(np.array([done[i] for i in range(len(a))]))
    y, both = a.y.to_numpy(), {"our frozen model": a[["lo", "mid", "hi"]].to_numpy(), MODEL: g}
    out = {"label": "Second look at the locked creators, no tuning", "posts": len(a), "usual views, average error": round(float(np.abs(y).mean()), 4)}
    err, tot = {}, {}
    for k, v in both.items():
        lo, mid, hi = v.T
        err[k] = np.abs(y - mid)
        tot[k] = hi - lo + 10 * (np.maximum(lo - y, 0) + np.maximum(y - hi, 0))      # interval score: width plus a penalty for misses, lower is better
        out[k] = {"average error (log views)": round(float(err[k].mean()), 4), "80% range held": round(float(((y >= lo) & (y <= hi)).mean()), 3),
                  "typical width, high / low": round(float(np.exp(np.median(hi - lo))), 2), "range score, lower is better": round(float(tot[k].mean()), 3)}
    ours, theirs = both
    cut = lambda p, q: 1 - p.mean() / q.mean()
    for name, d in (("average error", err), ("range score", tot)):
        lo, hi = interval(cut, d[ours], d[theirs])
        out[f"our {name} is lower by"] = [round(float(cut(d[ours], d[theirs])), 4), lo, hi]
        out[f"verdict on {name}"] = "we win" if lo > 0 else "the language model wins" if hi < 0 else "too close to call"
    return out


def main(step=""):
    if step == "sheet" or not SHEET.exists():
        lines = sheet()
    else:
        check_frozen()
        lines = json.loads(SHEET.read_text())
    if step == "sheet":
        print(prompt(lines, [0]), f"\n\n{len(lines)} posts, {math.ceil(len(lines) / BATCH)} requests to {MODEL}")
        return
    out = score(pd.read_parquet(ANSWERS), run(lines))
    (ROOT / "results" / "test2_gemini.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
