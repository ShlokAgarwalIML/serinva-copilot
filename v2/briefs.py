"""Prints the roster for each test brief. Usage: python -m v2.briefs [week number 0-4]"""
import sys
import time

import numpy as np

from app.language import rupees
from app.goal import views
from app.market import answer, data

BRIEFS = ["College stationery brand, ₹50,000", "A dating app, ₹10,00,000", "Sunscreen for college students, ₹10,00,000", "A personal finance app, ₹50 lakh",
          "A new consumer smartphone, ₹2 crore", "A single neighbourhood bakery, ₹40,000"]


def show(text, week, full=True):
    s = time.time()
    r = answer(text, week)
    print(f"\n=== {text}   [{r['product']}, for {r['group']}, {time.time() - s:.2f}s]")
    if r["status"] != "plan":
        return print(f"{r['status'].upper()}: {r['said']}")
    L = r["lines"]
    print(f"{len(L)} creators, {sum(x['posts'] for x in L)} posts | spent {rupees(r['spent'])} ({r['spent'] / r['budget']:.0%}) | {r['suitable']} of {r['looked_at']} creators suit it")
    print(f"at least {views(r['floor'])}, likely {views(r['mid'])}, up to {views(r['high'])} views | average fit {r['qualified']:.0%} | largest share {L[0]['spend'] / r['spent']:.0%}")
    tops = {}
    for x in L:
        tops[x["top"][0][0]] = tops.get(x["top"][0][0], 0) + x["spend"] / r["spent"]
    print("money by main subject:", ", ".join(f"{k} {v:.0%}" for k, v in sorted(tops.items(), key=lambda t: -t[1])))
    if r["said"]:
        print("note:", r["said"])
    for x in L[:12 if full else 0]:
        print(f"  {x['id']} fit {x['fit']:.2f} {x['posts']}x {rupees(x['price']):>10}  likely {views(x['views']):>10}  swing {x['sigma']:.2f}  viewers {x['age']:7s} {' '.join(f'{a} {b:.0%}' for a, b in x['top'])}")


if __name__ == "__main__":
    week = list(data()[0])[int(sys.argv[1]) if len(sys.argv) > 1 else 2]
    for t in BRIEFS:
        show(t, week)
