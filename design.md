# Serinva: working design record

Written as we built, 26 and 27 December 2026. Later sections replace earlier ones, so early plans and version 1 numbers are kept only as history. For the current design read [docs/system-design.md](docs/system-design.md); for the current numbers, [final_numbers.json](final_numbers.json).

**In one line:** a creator plan with a floor. It tells a brand the least it should expect for its money, and lets it check that promise against the past.

**Who it is for:** a brand manager with ₹10 lakh who must defend the plan to a boss before anyone knows if it will work.

**Why it matters:** on creators our model never saw, plans built on usual views fell short of their own forecast in 55% of campaigns. Managers get one confident number and find out too late.

## What the manager sees
1. **Says the goal.** "We're launching a sunscreen for college students and have ₹10 lakh." A plan appears straight away.
2. **Gets one page, not three reports.** Who to back, how much each, the floor, the likely middle, and the one thing most likely to prove it wrong.
3. **Is asked at most one question,** and only if the answer would move the money. The system plans for each possible answer first. If the plans match, it doesn't ask.
4. **Pushes back.** "Why not this creator?" shows the plan with them in it, and what the floor loses. "Cut it to ₹6 lakh" re-plans and says what was given up.
5. **Approves,** with a first payment now and later money leaning towards creators who deliver.
6. **Rewind.** Pick any past date, approve a plan, then reveal what those creators' paid posts really got. Losses are shown too.

## How the agents settle disagreements
They don't vote. Each may change only one thing, and every change is shown in rupees.

| Agent | Works out | What it may change |
|---|---|---|
| Influencer Intel (trained model) | Views of the next paid post, with a range | Sets the middle and the floor |
| Trend Scout | Which topic is likely to do well | What the video should be about. Never who is picked, the middle or the floor |
| Campaign Auditor | Whether the creator's viewers and subject suit the product; odd follower jumps | May remove a creator, limit an unclear audience to 15% of the budget, or hold payment until a question is answered or, for adults-only products, the creator's own viewer-age report is shared. Never raises anything |

**A real disagreement from our demo** (₹10,00,000 for a dating app, planned on 26 Feb 2019, simulated prices):
- Influencer Intel wanted **C037** for ₹3,88,000, the best reach in the plan at about 6.8 lakh views. The Auditor removed them: their videos point to teenagers, and this is an adults-only product.
- It also wanted **C210** for ₹1,96,500. Their viewers' age is unclear, so the limit is ₹1,50,000. Their price is above that, so they are out.
- **Cost of saying no:** the expected views fall from about 34 lakh to 31.4 lakh, and the floor from 18.2 lakh to 16.5 lakh. The manager sees this and why.

An odd follower jump never cuts anyone's money, because flagged creators did no worse in our tests. It holds the first payment until the creator answers a question.

The language model only reads the goal and writes sentences. Code rejects any figure that doesn't come from the model, the data or the manager. Simulated prices are labelled everywhere.

## Tests, fixed before the final build
A fifth of creators are locked away now and opened once. Training uses posts before 2019; testing uses 2019 posts and a two-week planning gap.

| # | Test | Pass mark | Early result (4% of data) |
|---|---|---|---|
| 1 | Error against the creator's recent average | Clearly lower | 11% lower than last 5 posts: pass |
| 2 | Error against a language model given the same facts | Clearly lower | Not run |
| 3 | 80% range per post | Holds 77% to 83% | 80%: pass |
| 4 | Plan's floor is reached | 87% to 93% of dates | 82% to 96%: close |
| 5 | Our plan against most-followed creators, four price rules | More views under all four | Three clear wins, one level |
| 6 | Our plan against "hot lately" creators | More views | Early trial: level |
| 7 | Leaning later money towards winners | More views, bad cases no worse | 4% to 6% more: confirm |
| 8 | Remove each agent in turn | Plan changes and gets worse | Not run |
| 9 | Invented figures in 200 test chats | Zero | Not run |

Anything that fails is dropped or reported as a failure. If test 6 stays level, we say so and lead with the floor.

> **Correction, 26 Dec (evening).** The early results for tests 4, 5 and 6 came from a flawed test: plans could see up to four weeks past their own date. With that fixed, a small trial (26 campaigns, one category) shows our plan level with "hot lately" (0.97 to 1.03 times its views) and level with most-followed creators under three of four price rules. The floor held on 96% of plans. The full-data run replaces all of these. The shortfall figure first quoted at the top had the same flaw; it now shows the locked result, 55%.
>
> **Test change, made before the full run:** posts are now forecast a random 2 to 6 weeks ahead, not exactly 2. This is harder and matches how plans are used.

## Final results (26 Dec, late). These replace every earlier number
The model was fixed and the pass marks written down (`results/pass_marks.md`) before the locked creators were opened, once.

| Test | 2019, creators used while building | Locked creators, never used | Result |
|---|---|---|---|
| Paid posts, creators | 40,856, 7,476 | 7,967, 1,754 | |
| 1. Error below usual views | 8.3% | **7.8%** [5.9, 9.7] | Pass |
| 1. Error below average of last 5 | 12.3% | **11.6%** [9.4, 13.7] | Pass |
| 2. Against an AI's guess (Claude, blind, 120 posts) | see below | Gemini on 300 posts: ready, not run yet | **Level so far: not passed** |
| 3. 80% range held | 80.6% | **81.0%** | Pass |
| 4. Plan floor reached (campaigns) | 91.5% of 350 | **94%** of 142 | Just above the original 87% to 93% band: too cautious |
| 5. Views against most-followed, four price rules | 1.3 to 4.8 times | **1.3 to 2.5 times** | Pass |
| 6. Views against "hot lately" | +3.9% | **+4.9%** (+2.8% to +10.5% by price rule) | Pass, small edge |
| 7. Staged payments, 3x to 20x cap | +4.9% to +8.1% | **+5.1% to +9.2%** | Pass |
| 8. Influencer Intel: views added | +12% | **+12%**, changes 81% of plans | Pass |
| 8. Trend Scout choosing creators | no gain | no gain | **Not passed, so its job changed** |
| 9. Figures not from the planner, 800 replies | 0 | | Pass |

- **Test 2.** On 120 posts the model and the blind AI guess were level (ours 1.5% lower, range -7% to 9%). The model is still needed: it gives tested ranges, does thousands of posts in seconds and repeats exactly. The AI's guesses leaned on recent ads, which led us to add three recent-ad signals (chosen on 2018 data).
- **Trend Scout** now advises what the video should be about. Its top topic beat an average topic by 5% to 18%, but only matched the topic that is always best. That is a link in the data, not proof of cause.
- **Bought views.** If one creator in ten bought 4 times the views on their last 5 posts, cheats' share of our money rose from 12% to 16%; for "hot lately" picking, from 13% to 26%. Our real views fell 1%.
- **Odd follower jumps** flag 0.2% to 0.3% of posts and do not predict worse results. Use them as a question before paying, never as a gain.
- **Against usual views**, plans are ahead clearly under one price rule and by about 2%, not proven, under the other three.
- **Floor.** Its safety margin was set after seeing 2019 results; the locked creators confirmed it. The locked pass mark was written as 85% to 95%, wider than the 87% to 93% first set, so by the first mark 94% is a narrow miss on the safe side. Gaming: 84% in 2019, 94% on 27 locked campaigns.
- Intervals for tests 5, 6 and 8 rest on five separate time blocks. The locked creators cover the same 2019 months.

### Is our floor worth more than a simple one?
Both methods got a floor set the same way: their own middle, cut by the amount that would have held for 90% of their 2018 campaigns. This is a second look at the locked creators, with nothing tuned (`results/floors.json`).

| Locked creators, 142 campaigns | Our plan | Usual-views plan |
|---|---|---|
| Floor held (target 90%) | 87% | 90% |
| Average views promised | 39.5 lakh | 34.6 lakh |
| Average promised if each held exactly 90% | **37.8 lakh** | 34.7 lakh |

- **At equal reliability we can promise 17% more views per campaign** [15, 20]: 9% to 10% more under three price rules, 43% more under the fourth. On the 2019 creators used while building it was 14%: 2% to 4% under three rules, 51% under the fourth.
- Set this simple way, our floor missed its target (83% in 2019, 87% locked), while the simple method's held. The floor we ship is the more careful one tested above, which held 94%.
- The "exactly 90%" row uses hindsight to make the comparison equal. It isn't a promise anyone could have made in advance.
- The gain comes from choosing better creators as well as from smaller forecast errors. We haven't separated the two.
- Don't quote "94% against 45%". That compares our careful minimum with their middle guess; our own middle was reached only 42% of the time.

**Reading messages.** Keyword rules understood 39 of 80 phrasings they were not written for. The app needs a language model to read messages; the rules are only the backup. It never supplies a figure.

## Lean v2 (27 Dec): frozen after one run on the locked creators
v1 stays archived as `v1_frozen`. The live app moved to Lean v2 later the same day.

**Pitch line:** Leak-free accuracy that matches v1, with a much smaller campaign overshoot (locked creators -1.5% vs -7.6%; open 2019 -2.3% vs -10.7%). Four very different model families landed within 1.4% of each other, so single-video accuracy has levelled off on this data. That is why campaign Floors and Staged Payments matter.

**Always say with it:** this was a second look at the locked creators. By price rule, Lean v2 missed by +11%, -4%, -5% and -6% there, so part of the -1.5% is misses cancelling out. The typical miss per rule fell only from 7.7% to 6.6% (open 2019: 10.4% to 4.8%).

**What changed:** v1 read the title, category and date of the video being bought, which a brand would not have. Lean v2 reads only past posts. Kept: past-content inputs, LightGBM with creator-sized ranges, and totals that allow for rare hits. Dropped because they did not help: sponsored gap, video age, three extra model families, shrinking forecasts before choosing.

| Locked creators (7,967 ads, 1,754 creators, 560 campaigns) | v1 published (leaked) | v1 fair | Lean v2 |
|---|---|---|---|
| Log error | 0.7423 | 0.7508 | 0.7464 |
| Lower error than usual views | 7.8% | 6.7% | 7.3% (5.4 to 9.1) |
| Median miss | 1.717x | 1.740x | 1.714x |
| Within 2x | 59.1% | 58.8% | 59.7% |
| Small creators' error | 0.786 | 0.791 | 0.780 |
| 80% range held / width | 81.0% / 2.46 | 81.0% / 2.49 | 81.9% / 2.44 |
| Floor reached | 92.9% | 93.8% | 91.8% |
| Most-likely bias | -7.6% | -6.7% | -1.5% |
| All campaigns added up | -5.0% | -6.4% | -0.1% |

All five marks in `results/v2_pass_marks.md` passed. Lean v2 vs fair v1: 0.6% better (-0.2 to +1.3, so not a proven gain). Vs v1 as published: 0.6% worse (-1.6 to +0.4).

**Resilience checks**
- **By quarter, locked:** error 0.737, 0.727, 0.654 and floor 92%, 91%, 95% in Q1, Q2, Q3. Open: error 0.745, 0.734, 0.710 and floor 92%, 91%, 81%. Q3 has few campaigns (20 locked, 52 open), and the open 81% is below our 85% line. There is no Q4 data.
- **Quotes moved by up to 30%:** floor still 91%. Views vs most-followed 1.75x (locked) and 2.30x (open); vs hot-lately +5% on both. Ahead under all four price rules on both sets, intervals above zero.
- **Only posts 30+ days old on the planning day (open):** still 7.8% better than usual views (6.9 to 8.7), so later-gained views do not explain the result.
- **Videos over and under 180 days old when counted (open):** 8.1% better on both. The youngest was 75 days old, so a 60-day cut removes nothing.

**Tests 7 and 8 repeated on Lean v2 (27 Dec, locked creators, no tuning).** Locked creators were already seen by v1's versions of these tests.

| | v1 | Lean v2 |
|---|---|---|
| Staged payments, 3x cap: extra later views from leaning towards early winners | +5.1% (4.1 to 6.1) | +5.2% (4.2 to 6.2) |
| The same, but judging the first post against Lean v2's forecast instead of usual views | not tested | +4.2% (3.3 to 5.2) |
| One campaign in ten, 3x cap: even split vs leaning | 0.92 vs 0.94 | 0.93 vs 0.96 |
| Influencer Intel: views with forecasts vs without | +12.0% (9.1 to 16.0) | +12.7% (10.4 to 14.2) |
| Trend Scout: views when it adjusts the plan | -0.2% (-0.9 to +0.2) | -0.1% (-0.2 to 0.0) |
| Auditor, adults-only: picks with a young audience | 24% to 0% | 22% to 0% |
| Auditor, adults-only: views kept | 57% | 58% |

- **Staged rule stays as it was:** compare the first post with *usual views*. Comparing with the forecast helps less, because a creator we expected to do well usually does well again.
- **The staged test does not depend on the forecast model,** so v1 and Lean v2 are nearly the same there. The small gap is 1,447 creators against 1,465.
- **Trend Scout still adds nothing to choosing creators.** Its use is choosing the topic (+5% to +18% over an average topic), but no better than the topic that is always best.
- Open 2019 agrees: staged +5.4% and +4.2%, Influencer Intel +13.8% (9.5 to 17.6).

## Changes agreed after the full run (26 Dec)
**Gaming.** The biggest gaming channels do worse on paid posts than forecast, and plans kept choosing them. Forecasts for each category's biggest tenth, and the rest, are now lowered (never raised) by what 2018 showed. Three versions were tried against the 2019 test, so the locked creators must confirm it. The app warns on gaming.

**Audience fit, the Auditor's main job.** Work out who the product is for: everyone, teens, students, adults, or adults only.
- Universal products: no audience check. Teen products: gaming and young-audience creators are a good match.
- Adults-only products: any clear sign of a young audience removes the creator, whatever their views. No one is paid until they share their own audience report. Alcohol, tobacco and betting also get a legal check.
- Unclear audience: at most 15% of the budget, and proof before payment.
- Ages are not public, so we show signs and reasons, never a percentage. Claude read the titles of the 224 demo creators and labelled each one. Repeated blind on 50 with different titles: same label for 44, and never young mistaken for adult or the reverse. That shows consistency, not accuracy, and nobody has checked these labels against real viewer ages. So for an adults-only product the app holds every creator's payment until they share the viewer-age report from their YouTube Studio. That report is the real check; our label only decides who to ask. Outside the demo, word lists leave 83% unclear.
- Newsrooms, company channels, and gambling, gun, vaping or cheating channels are never picked automatically.

**India.** 296 likely-Indian creators in the data (judged from titles). All posts: error 4.7% lower than usual views [2.8, 6.5]. Paid posts alone: too few creators (105) to show a gain. No recent YouTube data: the [API rules](https://developers.google.com/youtube/terms/developer-policies) forbid using it to create derived data.

**Views only.** We never forecast sales. The manager can enter real quotes and profit per sale to see the sales needed to break even.

## Choices made
- **Data:** YouNiverse, open licence (CC BY 4.0). Creator names replaced everywhere, including the code repository.
- **Build:** forecasts for each past date are worked out in advance, so the live site stays fast and stable. One web page works on phone and laptop. One command repeats every test.
- **Left out:** logins, live scraping, contacting creators, sales forecasts.

## What we admit
2019, English-language YouTube, no country field. Views, not sales. Paid posts found from their descriptions. Prices simulated: the demo uses ₹0.50 per usual view.

**When each number was recorded**
- **Followers: before the post.** Every follower number in the model, the prices and the tests is the latest weekly count on or before the planning day (`df_timeseries_en`), at least two weeks before the post. The late-2019 channel file (`df_channels_en`) was downloaded but is never used.
- **Views: after the post.** View counts, including those on past posts, were recorded in late 2019, not on the planning day. An older post had longer to collect views, so the "usual views" we use may be higher than a manager would have seen then. This affects every method we compare.
- **Who is in the data.** YouNiverse chose its channels in late 2019, so channels that had closed or stayed small by then are missing.

## What nobody may see
The app, Rewind, report and video show aliases and our own topic labels only. Never video titles, names, handles or links, and never exact views with an exact date, because together those could identify a creator. Views are rounded and dates shown by week. Titles stay in `data/`, which is never committed.

## Any product, any budget (27 Dec 2026; Lean v2 untouched)

**How it chooses.** Each creator gets a subject profile from their last 100 titles and tags before the planning day. A brief gets target subjects and subjects to avoid. Fit runs from 0 to 1; anyone under 0.5 is never offered. The score was set on our 224 labelled creators: channels scored near 50% were "about it" by label about half the time. Creators are ranked by expected views x fit. Lean v2 only supplies the forecasts.

**Pool.** 5,000 creators under aliases, 1,867 to 2,171 on any one planning week. No names, titles or links. The data has 15 YouTube categories, not 13; all 15 are in.

**Budget.** 3 creators at ₹25,000, 13 at ₹10 lakh, up to 60 at ₹5 crore. From ₹25 lakh, steady close-fitting creators can get 2 to 4 posts. Money that has no suitable home is handed back with a reason. Single-place businesses and trade products are refused.

| Brief | Creators / posts | Spent | At least / likely views | Where the money goes |
|---|---|---|---|---|
| ₹50,000 college stationery | 4 / 4 | 99% | 66,000 / 1.3 lakh | study 79%, art 21% |
| ₹10 lakh dating app | 13 / 13 | 100% | 18.4 / 27.4 lakh | lifestyle 44%, fashion 42%, relationships 14%, tech 0% |
| ₹10 lakh student sunscreen | 12 / 12 | 100% | 16.6 / 24.6 lakh | beauty 83%, fashion 17% |
| ₹50 lakh personal finance app | 10 / 19 | 3% | 1.7 / 2.8 lakh | career 51%, money 49% |
| ₹2 crore smartphone | 60 / 104 | 62% | 2.3 / 3.1 crore | phones 81%, tech 13%, photo 6%, software 1% |
| ₹40,000 neighbourhood bakery | refused | 0% | none | none |

**Checked on real 2019 results (open creators, not the locked ones):** 5,832 plans, 27 product types, 4 budgets, 2 price rules, 27 weeks. The floor held in 95.3% (91.4 to 97.3), so it is cautious against its 90% promise. Median result 2.1% above forecast. 2018, used for building: 95.5%, +10.5%. Some product rules were changed after the first 2019 run, so this is not a sealed test.

**Limits.**
- Fit is our own score, so "better fit" is partly true by construction. It is not proof of sales or interest.
- Finance: only 18 of that week's 2,228 creators are about money or careers. The data is thin, not the search.
- Age labels are estimates from titles. On unseen labelled creators the normal cut catches 66% of under-18 channels; the stricter cut for adults-only products catches 92% and wrongly drops 18% of others. YouTube Studio proof comes before payment.
- Prices are simulated. Viewer country is unknown and most creators are not Indian.
- ₹50,000 plans beat their forecast by 57% when all views are added up, because a few videos ran away. The median is +9.5%.
- Aliases hide names, but someone holding the same public dataset could try to match a creator by their numbers.
- 60 creators is our own ceiling, not a tested one.

## Test 2, closed: a general AI against Lean v2 (27 Dec 2026)

**Planned 300 posts; locked at 255 sequential posts after free-tier API overload (503s) exhausted daily quotas; zero cherry-picking.** The answers came in question order from 15 saved requests to one model. We chose to stop there rather than wait another day, before anyone had seen a score. The posts were in random order, so the first 255 are a random part of the 300. No more answers will be collected.

**Result: level, on error and on ranges.** `gemini-3.8-flash` for every post; Lean v2 stayed frozen.

| Forecaster | Average error (log MAE) | Middle miss | 80% range held | Range width (log) | Range score, lower is better |
|---|---|---|---|---|---|
| Lean v2 | 0.69842 | 1.683 times | 85.5% | 2.371 | 3.392 |
| `gemini-3.8-flash` | 0.71811 | 1.681 times | 76.9% | 2.014 | 3.438 |
| The creator's usual views | 0.73500 | 1.679 times | none | none | none |

- **Error:** Lean v2's is 2.74% lower; 95% bootstrap range 2.41% higher to 7.56% lower; paired sign-flip p = 0.273.
- **Closer to the real views:** Lean v2 on 129 posts, the AI on 126.
- **Ranges:** Lean v2's held more often but were wider. Its range score is 1.4% lower (4.7% higher to 7.2% lower).
- Asked 10, 15 or 30 posts at a time because of free limits and busy errors, not because of any result.
- Another look at locked creators, one paid post each. The AI saw v1's facts, including posting day and format, which Lean v2 does not use.

## Look and hosting
Silk look: black ground, blue, ivory and copper threads, Libre Caslon Display with Inter Tight. Hosted on Vercel's free plan at serinva.vercel.app, from the public repo `serinva-copilot`. `GEMINI_API_KEY` lives only in Vercel's project settings.
