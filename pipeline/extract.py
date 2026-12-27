"""Raw YouNiverse files -> data/posts.parquet (creators with disclosed paid posts) and data/weekly.parquet."""
import json
import subprocess
import sys
from collections import Counter
from multiprocessing import Pool, Semaphore

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from .config import DATA, EARLY_ROWS, FIRST, LAST, PUBLISHED_VIDEOS, RAW
from .label import is_paid

SCHEMA = pa.schema([("ch", pa.string()), ("date", pa.date32()), ("views", pa.float64()), ("paid", pa.bool_()),
                    ("cat", pa.string()), ("dur", pa.float32()), ("title", pa.string())])


def _parse(block: bytes):
    rows, seen, n, bad = [], set(), 0, 0
    lo, hi = str(FIRST), str(LAST)
    for line in block.split(b"\n"):
        if not line:
            continue
        n += 1
        try:
            o = json.loads(line)
            day = o["upload_date"][:10]
        except (ValueError, KeyError, TypeError):
            bad += 1
            continue
        seen.add(o["channel_id"])
        if lo <= day <= hi and o.get("view_count"):
            rows.append((o["channel_id"], day, float(o["view_count"]), is_paid(o.get("description")),
                         o.get("categories") or "", float(o.get("duration") or 0), o.get("title") or ""))
    cols = list(zip(*rows)) if rows else [[] for _ in SCHEMA]
    arrays = [pa.array(cols[0], pa.string()), pc.cast(pa.array(cols[1], pa.string()), pa.date32())]
    arrays += [pa.array(c, f.type) for c, f in zip(cols[2:], list(SCHEMA)[2:])]
    return pa.table(arrays, schema=SCHEMA), seen, n, bad


def _blocks(stream, gate, size=1 << 24):
    rest = b""
    while chunk := stream.read(size):
        head, sep, tail = (rest + chunk).rpartition(b"\n")
        rest = tail
        if sep:
            gate.acquire()          # stops the reader racing ahead and filling memory
            yield head
    if rest:
        gate.acquire()
        yield rest


def posts(src=RAW / "yt_metadata_en.jsonl.gz", out=DATA / "posts.parquet", workers=8, partial=False):
    tmp = out.with_suffix(".all.parquet")
    n = bad = 0
    total, paid, early = Counter(), Counter(), set()
    gate = Semaphore(workers * 3)
    p = subprocess.Popen(["gzip", "-dc", str(src)], stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL if partial else None)
    with Pool(workers) as pool, pq.ParquetWriter(tmp, SCHEMA) as w:
        for t, seen, k, b in pool.imap(_parse, _blocks(p.stdout, gate)):
            gate.release()
            if n < EARLY_ROWS:
                early |= seen
            n, bad = n + k, bad + b
            for col, c in ((t["ch"], total), (t.filter(t["paid"])["ch"], paid)):
                for v in pc.value_counts(col):
                    c[v["values"].as_py()] += v["counts"].as_py()
            w.write_table(t)
    code = p.wait()
    if not partial and (code or n != PUBLISHED_VIDEOS):
        sys.exit(f"read {n:,} videos (gzip exit {code}), expected {PUBLISHED_VIDEOS:,}")
    # a creator with the words in most descriptions is using boilerplate, not disclosing each ad
    keep = pa.array([c for c, k in paid.items() if total[c] >= 20 and k <= total[c] / 2])
    kept = 0
    with pq.ParquetWriter(out, SCHEMA) as w:
        f = pq.ParquetFile(tmp)
        for i in range(f.num_row_groups):
            t = f.read_row_group(i)
            t = t.filter(pc.is_in(t["ch"], keep))
            kept += len(t)
            w.write_table(t)
    tmp.unlink()
    pd.Series(sorted(early), name="ch").to_frame().to_parquet(DATA / "early.parquet")
    print(f"videos {n:,} unreadable {bad:,} | creators kept {len(keep):,} posts {kept:,}")


def weekly(src=RAW / "df_timeseries_en.tsv.gz", out=DATA / "weekly.parquet"):
    ch = set(pq.read_table(DATA / "posts.parquet", columns=["ch"])["ch"].unique().to_pylist())
    parts = [d[d.channel.isin(ch)] for d in pd.read_csv(
        src, sep="\t", usecols=["channel", "datetime", "views", "subs"], chunksize=2_000_000)]
    d = pd.concat(parts).rename(columns={"channel": "ch", "datetime": "week"})
    d["week"] = pd.to_datetime(d.week).dt.normalize()
    d.drop_duplicates(["ch", "week"]).sort_values(["ch", "week"]).to_parquet(out, index=False)
    print(f"weekly rows {len(d):,} creators {d.ch.nunique():,}")


if __name__ == "__main__":
    posts()
    weekly()
