"""Raw file -> data/v2/posts.parquet: one set of creators, with crawl date, tags and how each ad was disclosed.
Unless V2_SET=locked, locked creators are dropped before their lines are parsed, so nothing in v2 can see them."""
import json
import os
import re
import subprocess
from multiprocessing import Pool, Semaphore

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from pipeline.config import DATA, FIRST, LAST, PUBLISHED_VIDEOS, RAW, is_locked
from pipeline.extract import _blocks
from pipeline.label import _PAID, is_paid

SET = os.environ.get("V2_SET", "open")
OUT = DATA / ("v2" if SET == "open" else "v2_locked")
SCHEMA = pa.schema([("ch", pa.string()), ("date", pa.string()), ("crawl", pa.string()), ("views", pa.float64()), ("paid", pa.bool_()),
                    ("style", pa.int8()), ("early_note", pa.bool_()), ("cat", pa.string()), ("dur", pa.float32()), ("title", pa.string()), ("tags", pa.string())])
_ID = re.compile(rb'"channel_id": ?"([^"]+)"')
_BRAND = re.compile(r"(?:sponsored by|partnership with|thanks to)\s+(?:the\s+)?@?([A-Za-z0-9][\w'&.-]{2,})", re.I)
KEEP = None


def creators():
    ids = pc.unique(pq.read_table(DATA / "posts.parquet", columns=["ch"])["ch"]).to_pylist()
    early = set(pd.read_parquet(DATA / "early.parquet").ch)
    return {c for c in ids if is_locked(c, c in early) == (SET == "locked")}


def style(desc, title, tags):
    """0 = no ad, 1 = a mention, 2 = the sponsor is also in the title or tags, so the video is about it."""
    if not is_paid(desc):
        return 0, False
    b = _BRAND.search(desc)
    return (2 if b and b[1].lower() in f"{title} {tags}".lower() else 1), _PAID.search(desc).start() < 200


def _parse(block):
    rows, n, lo, hi = [], 0, str(FIRST), str(LAST)
    for line in block.split(b"\n"):
        if not line:
            continue
        n += 1
        ids = _ID.findall(line)
        if not any(i.decode() in KEEP for i in ids):
            continue
        o = json.loads(line)
        day = (o.get("upload_date") or "")[:10]
        if o["channel_id"] in KEEP and lo <= day <= hi and o.get("view_count"):
            t, g, d = o.get("title") or "", o.get("tags") or "", o.get("description") or ""
            s, e = style(d, t, g)
            rows.append((o["channel_id"], day, (o.get("crawl_date") or "")[:10], float(o["view_count"]), s > 0, s, e,
                         o.get("categories") or "", float(o.get("duration") or 0), t, g[:300]))
    return pa.table([pa.array(c, f.type) for c, f in zip(zip(*rows) if rows else [[]] * len(SCHEMA), SCHEMA)], schema=SCHEMA), n


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    KEEP = creators()          # inherited by the workers (fork)
    import multiprocessing as mp
    gate, n = Semaphore(27), 0
    p = subprocess.Popen(["gzip", "-dc", str(RAW / "yt_metadata_en.jsonl.gz")], stdout=subprocess.PIPE)
    with mp.get_context("fork").Pool(9) as pool, pq.ParquetWriter(OUT / "posts.parquet", SCHEMA) as w:
        for t, k in pool.imap(_parse, _blocks(p.stdout, gate)):
            gate.release()
            n += k
            w.write_table(t)
    assert p.wait() == 0 and n == PUBLISHED_VIDEOS, n
    d = pq.ParquetFile(OUT / "posts.parquet").metadata.num_rows
    print(f"{SET} creators {len(KEEP):,} videos read {n:,} kept {d:,}")
