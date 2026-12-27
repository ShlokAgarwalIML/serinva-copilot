# Lean v2: pass marks for the locked creators, written before the run (2026-12-27 04:22 IST)

**This is a second look at the locked set.** v1 was already scored on these creators. Lean v2 was built without loading them,
but their v1 results were known when these marks were written, so this is weaker proof than a first look.
One run. Whatever comes out is published. No change to Lean v2 afterwards.

## What Lean v2 is
Past-only inputs (Step 1), LightGBM, ranges sized to each creator and set on H2 2018 ads (Step 4), and campaign totals that allow for rare hits (Step 5).
Dropped: sponsored gap, video age, the three extra model families. It never reads the title, length, category or date of the video being bought.

## Marks
1. Forecast error on paid posts at least 5% below usual views
2. Forecast error no more than 1% worse than v1 with its leak removed. The comparison with v1 as published is reported next to it, whatever it shows
3. The 80% range holds 77% to 83% of the time
4. The campaign floor is reached in 85% to 95% of campaigns (ideal: 87% to 93%)
5. The "most likely" campaign figure is within 5% of what happened

## How each is measured, fixed now
- Error: average gap in log views, every creator counting equally, on ads from planning days in 2019. Marks 1 and 2 use the central figure; the 95% interval is printed too.
- Campaigns: Rs 10,00,000, up to 10 creators, every week and category with 25 or more creators, four simulated price rules pooled. Floor: share of campaigns that reached it.
- Mark 5: median of (real views / most likely views) minus 1, the same measure that gave v1 -10.7% and Lean v2 -2.3% on open 2019. All campaigns added together is printed too, along with each price rule.

## Known before the run
- v1's middle figure missed by about -10%, -7%, -10% and +2% (by price rule) on these creators, less than on open 2019. So the open-2019 claim of a "4x lower" overshoot may not repeat here.
- There are about 142 campaign pools, against 350 on open creators, and they overlap in time. One or two points on marks 4 and 5 is noise.

## Extra checks, not pass marks, no tuning
- Error, range and floor for each quarter of 2019. The data ends in September, so there is no Q4, and few campaigns fall in Q3.
- Every quote moved at random by up to 30%, five draws per campaign: does Lean v2 still get more views than most-followed and hot-lately under each price rule?

## Fingerprints (sha256)
- data/v2/lean.pkl c09f451f70a24e5267a1c1a0ece14ea551e4322b280619c3e7bc0adca4e3b7c4
- data/v2/v1_fair.pkl eba36981124078c33c6bcf0069f31ed4bdbe2442a2c548b014f4e7f1e649c162
- data/v2/text.npz 8599ae0363d47506b4b0533ac0a57905afa1fc93f720d46165de35da206da9b4
- data/v1_frozen/model.pkl 6b98deeb6f91eccf8dbec7bd281d56a6039ac795ec25746cc30775871f222211
- app/planner.py 8feedd19ae4226275935974ba5bdb269796d9398cd7a8df8ca36a9ff5f61a805
- pipeline/config.py 18df3416485df41c05a1558a96e8ec224cff7037e2d978778a15b1df66cc8fa0
- pipeline/features.py 477003ff8e19b372fa270c2b349eeb0cc241dd014e8fd925ff9691d71c27c7cf
- pipeline/model.py e6cc9048a2e94e5d79a7cb6e45f3a807b7cb2788f170108e3e27b2f86d11b757
- pipeline/evaluate.py 82dcf6123def520580487cba8b5872a1d78097bc1fff4a8f7f2f2ceadf74feac
- v2/extract.py 5691bb20d53446a2e84fa5303f90413bf535027ff68b9fd566bc2ef8e75c6ba9
- v2/features.py cad0e44fde7b3cc43176b9dc828fc154f09f76fd604595943096f3008c14e57a
- v2/score.py faf294491a8b515277611457bf1881e9ed09be930d2847e60d34025f012633a7
- v2/sponsored.py cd5575eab4bf202023bab00e8fcc3d7c9ff26687bc0c45d4a6d8880cb5a300f3
- v2/campaigns.py c6b15925245b0d09993d33ad3bfa9e401a1da2eb45c880a393b4b619001f0cb7
- v2/planner.py 182c036bfebff1b0049f119dc0ab9965b876d5080e1285bb4099acf49267eed7
- v2/model.py ef592b974566ae15aab3864e467dbb51e3be138f61252a3404d99c529bf2ed40
- v2/final.py 7265a649dfcfed813b6f4240757efb2f78f55d3046d53888b98f673c58da8dc7
