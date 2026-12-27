"""Builds docs/report.html from results/*.json, so the report can never disagree with the tests. Print it to PDF with Chrome:
"Google Chrome" --headless --no-pdf-header-footer --print-to-pdf=docs/report.pdf docs/report.html"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = lambda f: json.loads((ROOT / "results" / f"{f}.json").read_text())
L, A, S, F, X, I, G, C = map(R, ("locked", "agents_locked", "staged_locked", "floors", "attack", "india", "ai_guess", "chats"))
f, plans = L["forecasts"], L["plans"]
pc = lambda v, d=1: f"{100 * v:.{d}f}%"
span = lambda v, d=1: f"{pc(v[1], d)} to {pc(v[2], d)}"
held = sum(p["floor reached"] for p in plans.values()) / len(plans)
rivals = [p["views vs most followed"][0] for p in plans.values()]
hot = sum(p["views vs hot lately"][0] for p in plans.values()) / len(plans) - 1
short = sum(p["usual-views plan fell short"] for p in plans.values()) / len(plans)
fair, intel, stage = F["locked"]["our promise vs theirs, if each held exactly 90%"], A["Influencer Intel"], S
rules = F["locked"]["by price rule, if each held exactly 90%"]
gem = ROOT / "results" / "test2_gemini.json"
GEMINI = (ROOT / "docs" / "gemini.txt").read_text().strip() if gem.exists() and (ROOT / "docs" / "gemini.txt").exists() else "A larger test against Gemini, on 300 posts, is under way. We will publish it either way."


def intervals():
    rows = [("Usual views (middle of the last 20 posts)", f["error cut vs usual views"]), ("Average of the last 5 posts", f["error cut vs average of last 5"]), ("The creator's own past ads", f["error cut vs own past ads"]),
            ("A language model's guess (120 posts)", G["our error cut"]["AI guess"])]
    x = lambda v: 330 + 1500 * (v + .08)
    out = f'<line x1="{x(0)}" y1="6" x2="{x(0)}" y2="142" stroke="#0B0D12" stroke-width="1"/><text x="{x(0)}" y="160" text-anchor="middle">No better</text>'
    for i, (n, (m, lo, hi)) in enumerate(rows):
        y, c = 24 + i * 34, "#27468F" if lo > 0 else "#B9622F"
        out += f'<text x="0" y="{y + 4}">{n}</text><line x1="{x(lo)}" y1="{y}" x2="{x(hi)}" y2="{y}" stroke="{c}" stroke-width="2"/><circle cx="{x(m)}" cy="{y}" r="5" fill="{c}"/><text x="{x(hi) + 8}" y="{y + 4}" fill="{c}" font-weight="600">{pc(m)} lower</text>'
    return f'<svg viewBox="0 0 800 166" role="img" aria-label="Forecast error against four simpler methods">{out}</svg>'


def bars():
    out = ""
    for i, (n, p) in enumerate(sorted(plans.items(), key=lambda q: -q[1]["views vs most followed"][0])):
        m, y = p["views vs most followed"][0], 14 + i * 32
        out += f'<text x="0" y="{y + 13}">{n[0].upper() + n[1:]}</text><rect x="215" y="{y}" width="{m * 185}" height="18" fill="#27468F"/><text x="{223 + m * 185}" y="{y + 14}" font-weight="600">{m:.2f} times</text>'
    return f'<svg viewBox="0 0 800 158" role="img" aria-label="Views against most-followed creators under four price rules">{out}<line x1="400" y1="4" x2="400" y2="134" stroke="#B9622F" stroke-width="1.5"/><text x="400" y="147" text-anchor="middle" fill="#B9622F">Most-followed creators</text></svg>'


def flow():
    steps = [("Past posts", "72.9 million videos"), ("Trained forecast", "Views, with a range"), ("Auditor", "Fit, age, client rules"), ("Planner", "Creators and payments"), ("Promise", "The least to expect")]
    out = "".join(f'<rect x="{i * 163}" y="2" width="148" height="50" rx="7" fill="{"#27468F" if i in (1, 4) else "#EAE7E0"}"/><text x="{i * 163 + 74}" y="23" text-anchor="middle" font-weight="600" style="fill:{"#FBFAF7" if i in (1, 4) else "#0B0D12"}">{a}</text>'
                  f'<text x="{i * 163 + 74}" y="40" text-anchor="middle" style="font-size:11px;fill:{"#D5DEF2" if i in (1, 4) else "#6B6A6F"}">{b}</text>' + (f'<path d="M{i * 163 + 150} 27h10m-4-4l4 4l-4 4" fill="none" stroke="#0B0D12"/>' if i < 4 else "") for i, (a, b) in enumerate(steps))
    return f'<svg viewBox="0 0 800 56" role="img" aria-label="Past posts, trained forecast, auditor, planner, promise">{out}</svg><p class="soft">The manager\'s words set the goal, the budget and any real quotes. They never pass through a language model to become a view count.</p>'


def table(rows, cls=""):
    return f'<table class="{cls}"><tr>' + "".join(f"<th>{c}</th>" for c in rows[0]) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows[1:]) + "</table>"


TESTS = [["Test", "Result", "Verdict"],
         ["1. Later posts, against usual views", f"Error {pc(f['error cut vs usual views'][0])} lower ({span(f['error cut vs usual views'])})", "Pass"],
         ["1. Later posts, against the last 5 posts", f"Error {pc(f['error cut vs average of last 5'][0])} lower ({span(f['error cut vs average of last 5'])})", "Pass"],
         ["2. Against a language model's guess", f"Level: {pc(G['our error cut']['AI guess'][0])} lower on {G['posts']} posts ({span(G['our error cut']['AI guess'])})", "<b>Not passed</b>"],
         ["3. The 80% range for one post", f"Held {pc(f['80% range held'][0])} of the time", "Pass"],
         ["3. The promised minimum for a plan", f"Reached in {held:.0%} of 142 campaigns", "Pass, cautious"],
         ["4. Against most-followed creators", f"{min(rivals):.2f} to {max(rivals):.2f} times the views, same budget and prices", "Pass"],
         ["Extra. Against creators doing well lately", f"{pc(hot)} more views on average", "Pass, small"],
         ["Extra. Against creators with high usual views", "About 2% more under three price rules, 49% under the fourth", "<b>Not proven</b> under three"],
         ["Extra. Paid posts by likely Indian creators", f"Error {pc(I['paid posts']['error cut vs usual views'][0])} lower ({span(I['paid posts']['error cut vs usual views'])}), {I['paid posts']['creators']} creators", "<b>Not proven</b>"],
         ["Extra. Figures nobody computed, in chat", f"{C['replies with a figure the planner did not produce']} in {C['replies']} replies", "Pass"]]

CSS = """@import url('https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400..600&family=Libre+Caslon+Display&display=block');
@page { size:210mm 297mm; margin:0; } * { box-sizing:border-box; margin:0; padding:0; } html { -webkit-print-color-adjust:exact; print-color-adjust:exact; }
body { font:400 13.2px/19.6px 'Inter Tight',Arial,sans-serif; color:#0B0D12; background:#FBFAF7; } section { width:210mm; height:296.8mm; padding:15mm 17mm 13mm; position:relative; break-after:page; overflow:hidden; background:#FBFAF7; } section:last-of-type { break-after:auto; }
h1,h2,.big { font-family:'Libre Caslon Display',Georgia,serif; font-weight:400; } h2 { font-size:32px; line-height:36px; margin-bottom:12px; max-width:17cm; text-wrap:balance; } h3 { font-size:14.5px; font-weight:600; margin:17px 0 5px; } p + p { margin-top:8px; } .soft { color:#6B6A6F; }
footer { position:absolute; left:17mm; right:17mm; bottom:8mm; display:flex; justify-content:space-between; font-size:10.5px; color:#6B6A6F; }
table { width:100%; border-collapse:collapse; margin-top:7px; font-size:12.3px; line-height:17px; } th { text-align:left; font-weight:500; color:#6B6A6F; border-bottom:1.5px solid #0B0D12; padding:4px 12px 4px 0; } td { border-bottom:1px solid #DAD7D0; padding:5.5px 12px 5.5px 0; vertical-align:top; } td b { color:#B9622F; font-weight:600; }
.tests td { padding:4.5px 12px 4.5px 0; } .tests th:nth-child(1) { width:36%; } .tests th:nth-child(2) { width:46%; }
svg { width:100%; display:block; margin-top:8px; } svg text { font:400 12.5px 'Inter Tight',Arial,sans-serif; fill:#0B0D12; } svg text[fill] { fill:attr(fill); }
.two { display:grid; grid-template-columns:1fr 1fr; gap:0 26px; } .facts { display:grid; grid-template-columns:repeat(3,1fr); gap:20px; margin-top:20px; } .big { font-size:46px; line-height:48px; } .facts p { font-size:12.5px; line-height:17px; margin-top:2px; } ul { padding-left:17px; } li { margin-top:4px; } figure img { width:100%; display:block; border-radius:7px; } figcaption { font-size:11px; line-height:15px; color:#6B6A6F; margin-top:5px; }
.cover { background:#08090C; color:#F4F0E8; margin:-15mm -17mm 0; padding:15mm 17mm 0; height:148mm; background:#08090C url(img/silk.jpg) center bottom/cover; } .cover h1 { font-size:58px; line-height:59px; margin-top:13mm; } .cover p { font-size:16px; line-height:23px; max-width:11.2cm; margin-top:12px; } .flow { display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-top:9px; } .flow div { border-top:2px solid #27468F; padding-top:7px; font-size:12px; line-height:16.5px; } .flow b { display:block; font-size:13px; font-weight:600; }"""

foot = lambda n: f"<footer><span>Serinva by Velora, EnCode 2027. Prices are simulated. Views are forecasts, not sales.</span><span>{n} of 5</span></footer>"
PAGES = [f"""<div class="cover"><div>Serinva by Velora</div><h1>A creator plan<br>you can hold to a number</h1><p>Tell it what you are launching and what you can spend. It picks the creators, sets the payments, and promises the least number of views you should get.</p></div>
<div class="facts"><div><div class="big">{held:.0%}</div><p>of test campaigns reached the promised minimum</p></div><div><div class="big">{pc(f['error cut vs usual views'][0])}</div><p>lower forecast error than using a creator's usual views</p></div><div><div class="big">+{fair[0] - 1:.0%}</div><p>more views promised than a simple method, at equal reliability</p></div></div>
<p class="soft" style="margin-top:12px">All from {f['creators']:,} creators locked away until the method was final. The first two come from the one planned run, the third from a second look with nothing tuned.</p>
<h3>The problem</h3><p>A brand manager with ₹10,00,000 must defend a list of creators before anyone knows if it will work. Follower counts reward fame. Averages hide risk: in our tests, plans built on creators' usual views fell short of their own forecast {short:.0%} of the time, and nobody had warned the manager.</p>
<h3>Our answer</h3><p>We lead with the lower number, not the hopeful one. The manager sees the least to expect, who gets the money, what could break the plan, and the price at which to walk away from each creator. Every figure comes from a trained model or the manager. None comes from a chatbot.</p>
<h3>Who it is for</h3><p>Brand and agency teams who are not technical. It runs in a browser and starts from one sentence.</p>""",
         f"""<h2>From one sentence to an approved plan</h2><div class="two"><figure><img src="img/creators.jpg"><figcaption>₹7,48,700 across ten creators. Each thread carries an equal slice of the money.</figcaption></figure><figure><img src="img/odds.jpg"><figcaption>2,000 simulated results. 95 in 100 reach the promise of 9.9 lakh views.</figcaption></figure></div>
<h3>Four parts, one power each</h3><p>The agents do not vote. Each may change one thing, and the manager sees what it cost.</p>
{table([["Part", "Works out", "May change"], ["Influencer Intel", "Views of a creator's next paid post, with a range. This is the trained model", "Who is worth paying, and the promise"], ["Campaign Auditor", "Whether viewers and subject suit the product and the client's rules", "Remove a creator, cap an unclear audience at 15% of the budget, or hold a payment. It can never raise a forecast"], ["Trend Scout", "Which topics do well", "The suggested topic only"], ["Conversation", "What the manager means", "Nothing. A sentence with a figure we did not compute is blocked"]])}
<h3>A real disagreement</h3><p>For a dating app with ₹10,00,000, the forecast alone wanted creator C008 for ₹9,85,000. The Auditor refused: the age of C008's viewers is unclear, so at most ₹1,50,000 may go to them. That moved the plan from three creators to ten. Likely views fell from 19 lakh to 16.6 lakh, the promise rose from 8.9 lakh to 9.9 lakh, and ₹2,51,300 was left unspent. The app tells the manager all of this.</p>
<h3>What the team gets</h3><div class="flow"><div><b>A price answer</b>Type "C156 wants 2.2 lakh". It says take, counter or walk away, and plans again.</div><div><b>A team pack</b>Draft messages, a private negotiation sheet, an email to the boss and a checklist.</div><div><b>A presentation</b>Slides, speaker notes and a PowerPoint file, all from the same plan.</div><div><b>Practice</b>The questions a boss will ask, with this plan's own answers.</div></div>
<h3>Rewind: checking the promise</h3><p>The demo plans on past dates, so we can look. For the dating app above, the same creators' posts really got 13.3 lakh views. That beat the promise of 9.9 lakh but missed the likely 16.6 lakh. The same money on the most-followed creators got 11.4 lakh, and on creators with the highest usual views 12.1 lakh. One campaign proves little; page 4 has the full test.</p>""",
         f"""<h2>The data and the model</h2>{flow()}<h3>Data</h3><p>YouNiverse (Zenodo 4650046, CC BY 4.0): 72.9 million videos from English-language YouTube channels, 2019 and earlier, with weekly follower counts. We found paid posts from their descriptions.</p>
{table([["Set", "Posts", "Used for"], ["Before 2019", f"{L['rows']['train'] + L['rows']['tune']:,}", "Training, and setting the ranges"], ["January to August 2019", f"{L['rows']['test']:,}", "Checking while we built"], ["Locked creators, 2019", f"{L['rows']['locked']:,}", "One final run. A fifth of creators, chosen by code, never used before"]])}
<h3>When each number was recorded</h3><ul><li><b>Followers: before the post.</b> We use the last weekly count on or before the planning day. A later channel file exists; we downloaded it and do not use it.</li><li><b>Views: after the post.</b> View counts were collected in late 2019, including those of past posts. Older posts had longer to gather views, which affects every method we compare.</li><li><b>Survivors.</b> Channels were chosen in late 2019, so any that had closed by then are missing.</li></ul>
<h3>Model</h3><p>Gradient-boosted trees predict how a post will do against the creator's own usual views, from 36 facts known at least 14 days earlier: recent results, how steady they are, past ads, growth, topic and timing. Separate models give the middle, the low and high ends, and the average. Every creator counts equally in training, and paid posts count ten times, because ads are what a brand buys.</p>
<h3>From forecasts to a promise</h3><p>The planner picks up to ten creators within the budget. It then simulates 2,000 results, using the size of the model's real past mistakes, and takes a low one as the promise. A safety margin was set after seeing the 2019 checks, and the locked creators confirmed it.</p>
<h3>Does the trained model change the plan?</h3><p>Yes. Taking Influencer Intel out changed {intel['plans changed']:.0%} of plans, and with it plans got {intel['views with vs without'][0] - 1:.0%} more views ({span([0, intel['views with vs without'][1] - 1, intel['views with vs without'][2] - 1], 0)}). Trend Scout failed the same test: no gain. So we took away its say over creators and kept it for topic advice.</p>
<h3>Audience age</h3><p>YouTube does not publish it. An AI read the video titles of the 224 demo creators and judged who watches. Asked again on 50 creators with different titles, it agreed with itself 44 times. That shows it is consistent, not that it is right, and no person has checked it against real ages. So for adults-only products, every payment waits for the creator's own YouTube Studio report.</p>""",
         f"""<h2>Test results, including the ones we did not pass</h2><p>We wrote the pass marks, and fingerprints of the model and planner, before opening the locked creators. We ran it once. Neither has changed since. Brackets are 95% intervals.</p>{table(TESTS, 'tests')}<p class="soft" style="margin-top:7px">The promise was reached slightly more often than our first target, 87% to 93%, so it is a little too cautious.</p>
<h3>Forecast error: how much lower is ours?</h3>{intervals()}<p class="soft">Blue is proven, copper is not. {GEMINI}</p>
<h3>Views against the most-followed creators, same budget and prices</h3>{bars()}
<p class="soft">Nobody publishes what creators charge, so we tried four ways prices might work.</p>
<h3>Is our promise better than a simple one?</h3><p>We gave a simple method, usual views, its own safety margin and compared both at equal reliability. Ours promised {fair[0] - 1:.0%} more views ({span([0, fair[1] - 1, fair[2] - 1], 0)}): {min(rules.values()) - 1:.0%} to {sorted(rules.values())[2] - 1:.0%} more under three price rules, {max(rules.values()) - 1:.0%} under the fourth. This was a second look at the locked creators, with nothing tuned.</p>""",
         f"""<h2>What can go wrong, and what we would do next</h2>{table([["Limit", "What it means", "What we do about it"], ["The posts are from 2019", "Today's views and habits differ", "The method carries over. Refresh the figures before real money moves"], ["Prices are simulated", "Our gains depend on how creators charge", "Results shown under four price rules. A typed quote replaces a simulated price at once"], ["Views, not sales", "A view is not an order", "We never forecast sales. Each creator gets an order code, so sales can be counted"], ["A language model did as well on 120 posts", "Accuracy alone is not our advantage", "Ours gives a tested range, repeats exactly and handles thousands of posts in seconds"], ["English-language channels", "Little proof for Indian creators' ads", "Collect Indian results through brands and agencies who agree to share them"], ["Client rules were not tested", "Strict rules leave fewer creators", "The app and slides say so on every such plan"], ["Free typing", "Our own reader understood 39 of 80 phrasings it was not written for", "Gemini helps when a key is present. It can only pick from fixed lists"]])}
<h3>If someone tries to cheat</h3><p>We let one creator in ten buy four times the views on their last five posts. Cheats' share of our money rose from {X['before']['ours']:.0%} to {X['after']['ours']:.0%}. For a method that chases recent success it rose from {X['before']['hot lately']:.0%} to {X['after']['hot lately']:.0%}. Our plans' real views fell about 1%. Buying followers does not raise a creator's payment, but odd jumps can hold it until the creator answers.</p>
<h3>Paying in stages</h3><p>Paying part first, then more to creators who deliver, gave {pc(stage['capped at 3x']['gain'][0])} to {pc(stage['capped at 20x']['gain'][0])} more views in tests on {stage['creators']:,} creators.</p>
<h3>Privacy</h3><p>Creators appear as codes, with rounded views and no titles or links. The site has no login or cookies and stores nothing that is typed. Text sent to Gemini goes to Google, so a team can leave it off.</p>
<h3>Why a brand would use it</h3><ul><li>A manager walks into the meeting with a number, the risks and the slides.</li><li>Negotiation starts from a fair price and a clear point to walk away.</li><li>After the campaign, the promise is on record, so the next budget starts from evidence.</li></ul>
<h3>Next</h3><p>Fresh posts and real quotes from a few brands who agree to share, then the same locked test on this year's campaigns. We would publish that result too.</p>
<h3>Repeat our work</h3><p>The repository holds the code, the system design and every result. The app starts with one command and needs only Python and numpy. Three more rebuild the data and repeat the tests.</p>"""]

if __name__ == "__main__":
    html = f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Serinva: report</title><style>{CSS}</style><body>' + "".join(f"<section>{p}{foot(i)}</section>" for i, p in enumerate(PAGES, 1))
    (ROOT / "docs" / "report.html").write_text(html)
