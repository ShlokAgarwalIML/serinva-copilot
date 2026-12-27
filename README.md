# Serinva

**Type what you are launching and what you can spend. Serinva picks the creators, sets the payments, and promises the least number of views you should get.**

![The plan for a ₹10,00,000 sunscreen campaign](docs/img/plan.jpg)

By team Velora for EnCode 2027 (IIT Guwahati), Live2.ai problem "Spend It Right".

| | |
|---|---|
| Live app | [serinva.vercel.app](https://serinva.vercel.app) |
| Report, five pages | [docs/report.pdf](docs/report.pdf): data, model, test results, limits |
| System design | [docs/system-design.md](docs/system-design.md) |
| Headline numbers in one file | [final_numbers.json](final_numbers.json) |
| Every result we quote | [results/](results) |
| Working record of our decisions | [design.md](design.md) |

## Does it work?

We tested on 1,754 creators the model had never trained on: 7,967 paid posts from 2019, and 560 simulated campaigns of ₹10 lakh.

| The brief asks | Result | 95% interval |
|---|---|---|
| Does it beat a simple average on later posts? | Error **7.3% lower** than the creator's usual views (mean absolute error on log views) | 5.4 to 9.1% |
| | 11.1% lower than the average of their last five posts | 8.9 to 13.2% |
| Does it beat an AI's guess? | **Too close to call.** Our error was 2.7% lower on 255 posts. See the note below | 2.4% higher to 7.6% lower |
| Is an 80% range right 80% of the time? | **81.9%** | |
| Does the plan beat buying the most followed? | **1.75 times** the views, with every price moved by up to 30% | 1.68 to 1.85 |

**The promise.** 514 of 560 campaigns reached the promised minimum: **91.8%** (89.0 to 95.4), against a goal of 90%. Real prices are rarely public, so we tried four ways creators might charge. The promise held in 99, 91, 89 and 88% of campaigns.

**What each agent adds**

| Agent | Tested effect |
|---|---|
| Influencer Intel | 12.7% more real views than planning on usual views alone (10.4 to 14.2), averaged over four price rules. See the note below |
| Campaign Auditor | For adults-only products, creators with a young audience fell from 22% of picks to none. The plan kept 58% of its views |
| Trend Scout | No gain in choosing creators, so it only suggests a topic |

**Read these with the results**

- These creators were a **second look**. Our first version had been scored on them once. We wrote the [pass marks](results/v2_pass_marks.md) first, then ran the new version one time.
- Our first version had seen the title, topic and exact date of the video being bought. A real buyer cannot know those, so we removed them. Its lead over usual views fell from 7.8% to 6.7%. We rebuilt the model without them, and it reached 7.3%.
- The live app uses the same forecasts with a wider planner, for any product and budget. That planner has its own test: 95% of 5,832 plans kept their promise, on creators whose earlier posts were in the training data.
- **The AI's guess is level with ours.** Planned 300 posts; locked at 255 sequential posts after free-tier API overload (503s) exhausted daily quotas; zero cherry-picking. The answers came in question order from 15 saved requests to one model. We chose to stop there rather than wait another day, before anyone had seen a score.

  | 255 posts | Lean v2 | `gemini-3.8-flash` |
  |---|---|---|
  | Average error (log MAE) | 0.698 | 0.718 |
  | Closer to the real views | 129 posts | 126 posts |
  | 80% range held | 85.5% | 76.9% |
  | Average range width (log) | 2.37 | 2.01 |
  | Range score, lower is better | 3.39 | 3.44 |

  Our error was 2.7% lower, with a 95% range from 2.4% higher to 7.6% lower (paired p = 0.27). Our ranges held more often because they were wider, so ranges are level too. The AI was given the facts our first version used, including the posting day and format, which Lean v2 never sees. An earlier try with another AI on 120 posts was also level. We did not test plans built from an AI's guesses. ([scores](results/test2_lean_v2.json), [every answer](results/test2_gemini_raw.jsonl))
- **The 12.7% is uneven.** We split it by price rule on the creators used while building. The gain was 2 to 3% under three rules and 56% when price follows usual views ([results](results/v2_by_price.json)). Expect the small figure unless creators charge by their usual views.
- For paid posts by likely Indian creators, there is too little data to show a gain.

## What a manager can do

1. **Say it in plain words.** "Our new sunscreen for college students. We have ₹10,00,000." It asks only for what is missing.
2. **Push back.** "Why not C5268?" tries that creator for real and shows what the promise becomes. "Cut to ₹6 lakh" shows what you gave up.
3. **Enter real prices.** Type a creator's quote and it answers: take it, counter it, or walk away.
4. **Set the client's rules.** Or use **Your own shortlist**: type an Indian Reels or YouTube creator's price and recent views, and it shows where the risk sits. No scraping.
5. **Approve.** A quarter is paid first. The rest waits for a clear ad label, seven days live and confirmed views.
6. **Hand it over.** Slides with speaker notes, a PowerPoint file, draft messages to creators, and a share poster.
7. **Check it.** See what those creators' next posts really got. "Show me a miss" opens a plan that failed.

| "Why not this creator?" | The Auditor on a dating app |
|---|---|
| ![The answer to why not C5268](docs/img/whynot.jpg) | ![Creators refused for a dating app](docs/img/auditor.jpg) |
| **What really happened** | **Your own shortlist** |
| ![Real views next to the promise](docs/img/real.jpg) | ![A shortlist tested against ours](docs/img/own.jpg) |

## Run it

You need Python 3.12 or newer. No account, database or data download.

```bash
pip install -r requirements.txt
python3 -m app.main
```

Open http://localhost:8027.

**Optional:** put `GEMINI_API_KEY=...` in a file named `.env`. Gemini then helps read messages our own reader is unsure about. It never supplies a figure or picks a creator. Those messages go to Google, so leave the key out for confidential campaigns.

## Reproduce the results

```bash
pip install -r requirements-pipeline.txt
make test       # unit tests, under a minute
make data       # downloads 14 GB, prepares it and trains the model
make results    # repeats the tests on creators used while building
make locked     # repeats the one run on the locked creators
```

- `make test` works without the download. The rest needs about 40 GB of free disk space.
- `make results` and `make locked` compare the main scorecard with what we published and print every number that differs. On our machine, training again gave the same forecast for all 40,856 test posts, and the open scorecard matched in full.
- `make v1` repeats the tests we ran only on the first version: made-up figures in chat, creators who buy views, and Indian creators.

## Data and privacy

- **Source:** [YouNiverse](https://zenodo.org/records/4650046) by Horta Ribeiro and West ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), 72.9 million videos from English-language YouTube channels, up to 2019. We train on 656,333 posts from before July 2018.
- **Why 2019 data, and no Instagram?** Newer data needs permission we don't have. YouTube [limits](https://developers.google.com/youtube/terms/developer-policies) keeping channel statistics to 30 days unless the owner agrees, and we need years of history. Instagram [bans](https://help.instagram.com/581066165581870/) automated collection without permission. So we used open research data, and next we would ask creators to connect their own accounts.
- **When each figure was recorded.** Follower counts come from that channel's weekly history, up to the planning day. Views were counted once, in late 2019, after the posts we predict.
- **Creators are codes.** No names, channel links or video titles are in this repository. Views are rounded.
- **Prices are simulated** until you type a real quote. The app says so beside the plan.
- **Viewer ages are an AI's reading of video titles.** No person has checked them, so adults-only plans wait for the creator's own report.
- **Our server does not store or log what you type.**

## Limits

- It predicts views, not sales.
- Views are not different people. Someone who watches two of the creators counts twice.
- A promise is a tested forecast, not a refund. About 1 in 10 is missed, and the first quarter is paid either way.
- The posts are from 2019. The method carries over, but the numbers must be learned again on current posts before real money moves.
- Client rules were not part of the tests, so treat a plan with strict rules more carefully.

## Where things are

| Folder | What it holds |
|---|---|
| `app/` | The site: conversation, planner, Auditor, quotes, team pack, slides |
| `v2/` | The model we ship, Lean v2, and its tests |
| `pipeline/` | Data preparation, our first version and its tests |
| `results/` | The output of every test, including those that did not pass |
| `scripts/` | Data download, the comparison with Gemini, the repeat of our final test |
| `tests/` | Unit tests |
