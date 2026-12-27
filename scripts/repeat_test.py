"""Repeats our final test on your own copy and compares it with what we published. The published file is never touched.
Usage: python3 scripts/repeat_test.py open|locked      Result: results/repeat_open.json or results/repeat_locked.json

v2.final refuses a second locked run, so that we could not try again until we liked the answer. This script is for everyone else.
It checks that the code is the frozen code. A model you trained yourself is not our file, so its fingerprint is only reported."""
import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def gaps(a, b, at=""):
    """Every number that differs by more than a rounding error, as (where, published, repeated)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [g for k in sorted({*a, *b}) for g in gaps(a.get(k), b.get(k), f"{at} > {k}" if at else k)]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [g for i, (x, y) in enumerate(zip(a, b)) for g in gaps(x, y, f"{at}[{i}]")]
    close = a == b or (isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= 1e-6 * max(1, abs(a)))
    return [] if close else [(at, a, b)]


def fingerprints(root=ROOT):
    """(code files that changed, model files that are not ours)."""
    marks = re.findall(r"^- (\S+) ([0-9a-f]{64})$", (root / "results/v2_pass_marks.md").read_text(), re.M)
    off = [f for f, h in marks if not (root / f).exists() or hashlib.sha256((root / f).read_bytes()).hexdigest() != h]
    return [f for f in off if not f.startswith("data/")], [f for f in off if f.startswith("data/")]


def main(which):
    code, models = fingerprints()
    if code:
        sys.exit(f"These files are not the frozen ones, so this would not be the same test: {', '.join(code)}")
    print("Model files with another fingerprint than ours:", ", ".join(models) or "none")
    from v2 import final
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "results").mkdir()
        (Path(t) / "data").symlink_to(ROOT / "data")
        final.DATA, final.check_frozen = Path(t) / "data", lambda: None          # reads the same data, writes its result in t
        final.main(which)
        shutil.copy(Path(t) / f"results/v2_{which}.json", ROOT / f"results/repeat_{which}.json")
    off = gaps(*(json.loads((ROOT / f"results/{n}_{which}.json").read_text()) for n in ("v2", "repeat")))
    print("\nSame as published, every number." if not off else "\nDifferent from published:\n" + "\n".join(f"{w}: {a} -> {b}" for w, a, b in off))


if __name__ == "__main__":
    if sys.argv[1:] not in (["open"], ["locked"]):
        sys.exit(__doc__)
    main(sys.argv[1])
