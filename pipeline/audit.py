"""Campaign Auditor: patterns worth checking before paying. A flag is a question, never an accusation."""
import numpy as np

JUMP = .05       # followers up at least 5% in a week...
TIMES = 8        # ...and at least 8 times the creator's normal weekly gain...
QUIET = 1.5      # ...while that week's views stayed below 1.5 times normal
LOOKBACK = 26    # weeks


def audit(weekly, day):
    """weekly = (day numbers, followers, total views). Uses only weeks up to `day`."""
    clear = dict(flag=False, reason="", week=None)
    if weekly is None:
        return clear | dict(reason="no_history")
    wk, subs, views = weekly
    j = np.searchsorted(wk, day, side="right")
    s, v, w = subs[max(0, j - LOOKBACK - 1):j], views[max(0, j - LOOKBACK - 1):j], wk[max(0, j - LOOKBACK - 1):j]
    if len(s) < 13:
        return clear | dict(reason="no_history")
    ds, dv = np.diff(s), np.maximum(np.diff(v), 0)
    usual_s, usual_v = max(np.median(np.maximum(ds, 0)), 1), max(np.median(dv), 1)
    odd = (ds > JUMP * np.maximum(s[:-1], 1)) & (ds > TIMES * usual_s) & (dv < QUIET * usual_v)
    if not odd.any():
        return clear
    k = int(np.flatnonzero(odd)[-1])
    return dict(flag=True, reason="followers_jumped_views_did_not", week=int(w[k + 1]))
