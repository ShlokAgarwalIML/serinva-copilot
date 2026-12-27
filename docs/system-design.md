# System design

One rule shapes everything: **AI may read, but only tested code may produce a number.**

```mermaid
flowchart LR
  M[Manager's words] --> R[Our reader]
  R -->|unsure| G[Gemini, optional]
  G -->|a choice from a fixed list| R
  R --> A[Campaign Auditor<br/>age, fit, client rules]
  I[Influencer Intel<br/>Lean v2 forecasts] --> A
  A --> P[Planner<br/>2,000 simulated results]
  Q[Real quotes] --> P
  T[Trend Scout<br/>topic advice only] --> S
  P --> S[Promise, creators, payments]
  S -->|manager approves| D[Slides, messages, staged payments]
  S --> W[What really happened]
```

## The model, Lean v2

It forecasts one thing: the views of a creator's next paid post, with a range.

1. **Start from normal:** the middle of the creator's last 20 posts.
2. **Forecast the distance from normal.** Two LightGBM forecasts are averaged. They read 96 facts, all known on the planning day: how recent posts did, how steady they are, how past ads did, growth, topics and gaps between posts.
3. **Forecast our own error.** A third LightGBM model sizes the range for each creator. Conformal calibration on ads from the second half of 2018 then sets how wide 80% must be.
4. **Never use the video being bought.** Its title, topic, length and exact date do not exist yet. The model is told only what a buyer already knows: that it is an ad, the planned month and how many weeks away it is.

| Data | Used for |
|---|---|
| 656,333 posts before July 2018 | Training |
| 24,392 paid posts, July to December 2018 | Setting how wide the ranges are |
| 40,856 paid posts, 2019 | Checking while we built it |
| 7,967 paid posts, 2019, by 1,754 other creators | The locked test |

LightGBM, CatBoost, a Huber regression and a neural network came within 1.4% of each other, so we kept the simplest.

## How a promise is made

- The planner plays each plan 2,000 times. Creators can have a bad month together, and rare hits and flops are included.
- The promise is the number of views that 90 in 100 of those results reach.
- It searches for the creators with the most views from people who suit the product, not the most views of any kind.
- It leaves money unspent when more creators would not improve the plan at a fair price.

**Two planners, and why it matters.** The locked test used `v2/planner.py`, for ₹10 lakh and up to ten creators. The live app uses `app/roster.py`, with the same forecasts, for any product and budget. It has its own test in `v2/universal.py`: 5,832 plans across every product type and four budgets, 95% kept. Those creators' earlier posts were in the training data, so it is a weaker proof than the locked test.

## Who may change what

Agents do not vote. Each has one power, and its effect is shown to the manager.

| Agent | Works out | May change |
|---|---|---|
| Influencer Intel | Views of the next paid post, with a range | Who is worth paying, and the promise |
| Campaign Auditor | Whether viewers and subject suit the product | Refuse a creator, cap an unclear audience at 15% of the budget, hold a payment. It can never raise a forecast |
| Trend Scout | Which topic does well | The suggested topic only. It failed our test for choosing creators |

The manager approves every plan. Nothing is sent or paid by the app.

## While the site runs

`app/main.py` is a small Python server with one page and one address, `POST /api`. The browser holds the conversation and sends it with each request. The server then works the plan out again, so a changed browser can ask for a different plan but cannot plant a false figure. NumPy is the only library it needs.

| File in `app/` | Job |
|---|---|
| `desk.py` | Holds the brief, quotes and changes, and turns them into one plan |
| `brief.py`, `niches.py` | Work out what is being sold and whose videos suit it |
| `goal.py`, `language.py` | Read changes and money. Block any sentence with a figure we did not compute |
| `reader.py` | Asks Gemini about messages our own reader is unsure about |
| `market.py`, `roster.py`, `planner.py` | Load the forecasts, choose creators, set the promise |
| `audience.py`, `rules.py`, `gates.py` | Viewer age, client rules, and what must be true before the second payment |
| `deck.py`, `pack.py` | Slides, PowerPoint, and draft messages |

`app/data/` holds forecasts for 5,000 creators across five planning weeks, under codes, with rounded views.

## Where it runs

- **Hosting:** Vercel, in Mumbai. `api/index.py` passes every request to the same server used on a laptop.
- **Key:** `GEMINI_API_KEY` lives only in Vercel's project settings, or in a local `.env` that git ignores.
- **Without Gemini,** or when its free limit is used up, the app still plans. It only understands fewer phrasings.

## Safety

- Every request is checked for size, week, codes, prices and rules. Anything unexpected is refused.
- Gemini chooses from a fixed list. It may word a short answer from facts we give it, and that answer is dropped if it holds any figure or creator of its own. In 800 test replies, all 800 planted figures were blocked.
- Text typed by a manager is treated as data, never as instructions to the AI.
- The page runs scripts only from its own server. Fonts come from Google Fonts.
- Our server stores and logs nothing you type. There is no login and there are no cookies.
- Draft messages to creators never show the budget, other creators, or the most we would pay.
- Approving a plan gives it a code made from the week, the payments and the promise. If any of them changes, the code no longer matches.

## Known limits

- The planner's search is fast, not exhaustive. Now and then "Why not this creator?" finds a better plan, and the app says so.
- A creator who buys views can still get in. When one in ten creators bought four times their views, they took 16% of our money, up from 12%. Picking whoever is hot gave them 26%. We ran this test on our first version.
- Most of the forecasts' gain over planning on usual views comes from one price rule: 56% there, 2 to 3% under the other three (`python3 -m v2.by_price`, open creators).
- On single posts, a general AI's guess is as good as ours: 2.7% lower error for us on 255 posts, with a 95% range from 2.4% higher to 7.6% lower.
- Views are not different people. Two creators can share viewers, and public data does not show how many.
- Follower counts are from each channel's weekly history up to the planning day.
- Views were counted once, in late 2019, so older posts had longer to collect them. Channels that had closed by then are missing.
