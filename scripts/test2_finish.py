"""Finishes Test 2 in smaller requests, without touching test2_llm_baseline.py. Every answer still comes from one model.

  python3 scripts/test2_finish.py                              the original model, 15 posts at a time, for at most 30 minutes
  python3 scripts/test2_finish.py gemini-3.5-flash-lite 30     a separate, complete run of another model, kept in its own file"""
import signal
import sys
import time
import urllib.error

import test2_llm_baseline as t

WAITS, CAP = (180,) * 4, 1800      # 3 minutes after each "busy" reply, as each try may count against the day's 20; the run stops at CAP


def ask(lines, ids, send):
    for wait in (*WAITS, None):
        try:
            return t.parse(send(t.prompt(lines, ids)), ids)
        except urllib.error.HTTPError as e:
            why = e.read().decode(errors="replace")
            if wait is None or not t.temporary(e.code, why):      # a daily limit stops at once
                raise RuntimeError(f"Gemini refused the request ({e.code}): {why[:600]}") from None
            wait = max(wait, t.MINUTE) if e.code == 429 else wait
            print(f"posts {ids[0]} to {ids[-1]}: HTTP {e.code}, waiting {wait}s", flush=True)
            time.sleep(wait)
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise RuntimeError(f"No usable answer: {e!r}") from None


def late(*_):
    sys.exit(f"Stopped at the {CAP // 60}-minute cap. Everything answered so far is saved.")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        t.MODEL = sys.argv[1]
        t.RAW = t.ROOT / "results" / f"test2_raw_{t.MODEL}.jsonl"
    t.BATCH, t.ask = int(sys.argv[2]) if len(sys.argv) > 2 else 15, ask
    signal.signal(signal.SIGALRM, late)
    signal.alarm(CAP)
    print(len(t.run(t.json.loads(t.SHEET.read_text()))), "posts answered by", t.MODEL)
