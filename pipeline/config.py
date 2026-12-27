import os
from datetime import date
from pathlib import Path
from zlib import crc32

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
DATA = Path(os.environ.get("SIR_DATA", ROOT / "data"))   # override for trial runs
FIRST, TUNE, TEST, LAST = date(2016, 1, 1), date(2018, 7, 1), date(2019, 1, 1), date(2019, 8, 15)
GAP = 14                 # days between approving a plan and the post going live
EARLY_ROWS = 4_000_000   # creators in these rows were seen in early checks, so they are never locked
PUBLISHED_VIDEOS = 72_924_794


def is_locked(ch: str, early: bool) -> bool:
    return not early and crc32(ch.encode()) % 5 == 0
