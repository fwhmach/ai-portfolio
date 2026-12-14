# 02 · Market Brief Generator

A Python pipeline that pulls the last 24 hours of headlines from public RSS feeds, scores each one with an LLM, ranks them in code, and writes a ranked daily market brief for an Australian investment committee audience.

**Skills shown:** chaining LLM calls · prompt templates · structured output (JSON schema) · RSS parsing · evaluating LLM output.

---

## How it works

```
[Fetch]  RSS feeds ──feedparser──► headlines from the last 24h
[Score]  headlines + score template ──► LLM call 1 ──► strict JSON scores
[Rank]   Python: validate, clamp to 1–5, weight, sort      ← code, not the model
[Write]  top N + brief template ──► LLM call 2 ──► Markdown brief
[Save]   outputs/brief_YYYY-MM-DD.md  +  brief_YYYY-MM-DD.json (audit trail)
```

| Step | Who does it | Why |
|---|---|---|
| Score each headline (impact, Australian relevance, category, reason) | LLM, call 1 | Judgment on unstructured text |
| Check completeness, clamp scores, apply weights, sort | Python | Rules should be visible, testable and repeatable |
| Write the brief from the top N only | LLM, call 2 | Summarising and phrasing |

**Ranking rule:** `rank_score = 0.6 × market_impact + 0.4 × au_relevance`, defined in code, not in the prompt.

## Design decisions

- **Chained calls, not one big prompt.** Each step has one job, and the JSON hand-off between them is saved, so any ranking can be traced back to its scores and the model's stated reason.
- **The model judges; code calculates.** Lesson carried over from Project 01. The model returns scores only; Python checks every headline came back, forces scores into 1–5 and applies the weights.
- **Facts never pass through the model.** The scorer returns only an `id` plus its judgments. Titles, links and dates are joined back in Python by `id`, so they can't be miscopied.
- **Prompts are files, not code.** `prompts/system.txt`, `score.txt` and `brief.txt` use `$slot` templates (`string.Template`). Prompt changes are committed separately, so the Git history documents how the instructions evolved.
- **Calibration anchors.** The score prompt gives concrete examples at each end of both scales (e.g. a central bank rate decision = 5), so a Fed or RBA decision isn't under-scored for Australian relevance just because it happened offshore.

## Project structure

```
02-market-brief/
├── market_brief.py      # the pipeline
├── check_feeds.py       # tests each feed URL before running
├── prompts/
│   ├── system.txt       # standing analyst brief (both calls)
│   ├── score.txt        # template for call 1
│   └── brief.txt        # template for call 2
└── outputs/             # dated briefs + audit JSON (test1/test2 = consistency check)
```

## Running it

```bash
cd 02-market-brief
source venv/bin/activate
pip install openai python-dotenv feedparser   # first time only
python check_feeds.py                          # confirm all feeds respond
python market_brief.py                         # last 24h, top 8
python market_brief.py --hours 72 --top 5      # quiet days / Mondays
python market_brief.py --out outputs/test.md   # test run; keeps today's brief
```

Needs a `.env` file containing `OPENAI_API_KEY=...` (never committed). Running twice on the same day overwrites that day's brief unless `--out` is used.

**Feeds:** RBA media releases, US Federal Reserve press releases, Guardian Australia Business, ABC Business.
**Model:** `gpt-6.1-terra`.

---

## Evaluation: Mon 14 Dec 2026

Three runs, all on a 24-hour window:

| Run | When | Output files |
|---|---|---|
| A | Evening, first run | `brief_2026-12-14.md` / `.json` |
| B | A few hours later | `test1.md` / `.json` |
| C | Straight after B | `test2.md` / `.json` |

### What came in

| | Count |
|---|---|
| Headlines fetched (each run) | 21 (Guardian AU Business 7, ABC Business 14) |
| RBA / Fed items in window | 0 (no releases in the 24 hours) |
| Headlines scored | 21 of 21 in every run: none skipped |
| Sent to the brief writer | Top 8 |
| Items in the final brief | A: 4 · B: 3 · C: 3 (duplicates merged) |

Between A and B, the Guardian feed rotated one item out (Bank of England rate expectations) and one in (BP's North Sea exit). Runs B and C had identical input.

### Results by check

| Check | Result | Notes |
|---|---|---|
| Coverage | ✅ | All 21 ids returned in every run; no "skipped ids" warning |
| Off-topic filtering | ✅ | ABC's local and general stories (gallery opening, island renaming, newsroom dispute, Indian mine rescue) scored at or near 1/1 and ranked last in every run. The planned category-tag filter isn't needed yet |
| Score sanity | ✅ | Woolworths cyber-attack 3/5 in every run; Bank of England expected hike 4/2 (run A). Defensible calls |
| Category accuracy | ⚠️ | Mostly right, but unstable on borderline items (see Consistency). A Guardian live blog was tagged `fx` in run A because its summary mentioned sterling, although its headline is about the Meta outage |
| Duplicate handling | ✅ | Woolworths stories in the top 8 (5 in A, 6 in B and C) were merged into one brief item, as the template instructs |
| Faithfulness | ✅ | Every figure in the briefs ($180m, $50,000 a week, US$15,000) appears in a source headline. Context such as "beverage supplier" came from the scorer's `reason` field |
| Invented numbers | ✅ | None found |
| Order kept | ✅ | Each brief follows its ranked order |
| Links | ⚠️ | All links are real, but in B and C the Guardian Woolworths article is cited under both the Woolworths and the Australia Post items, because its headline mentions both |
| Consistency, same input (B vs C) | ✅ | Top 8 identical, same order, same rank scores. Briefs had the same 3 stories in the same order; only the wording and watch list differed |
| Consistency, hours apart (A vs B) | ⚠️ | Small score shifts moved stories across the top-8 cut-off and changed the brief (details below) |
| Cost | ✅ | ≈ US$0.013–0.014 per run (details below) |

### Consistency in detail

**Same input, back to back (B vs C):**
- Top 8: identical ids, order and rank scores.
- All 21 rank scores matched except one: BP's North Sea exit, 1.6 → 2.0 (Australian relevance 1 → 2).
- 3 of 21 categories changed: Woolworths shares (`company` ↔ `equities`), WA power disconnections (`other` ↔ `regulation`), Tasmanian columnist (`company` ↔ `other`).
- Briefs: same 3 stories in the same order. Wording differed; the watch list had 2 bullets in B and 3 in C.

**A few hours apart (A vs B), on headlines present in both runs:**

| Headline | Run A (impact/AU → rank) | Run B | Effect |
|---|---|---|---|
| 4 Woolworths supplier stories (Perth, Tasmania, $50k a week, WA) | 2/3 → 2.4 | 2/4 → 2.8 | Moved above the tied group |
| Meta outage live blog | 3/2 → 2.6, `fx` | 2/2 → 2.0, `company` | Dropped out of the top 8 |
| Meta outage news story | 2/1 → 1.6 | 2/2 → 2.0 | |
| Regional tourism and inflation | 2/3 → 2.4 | 1/2 → 1.4 | |

Combined with the feed rotating the Bank of England story out, the brief changed from 4 items (Woolworths, Bank of England, Meta/sterling, silver mine) to 3 (Woolworths, silver mine, Australia Post).

**Takeaway:** the pipeline is repeatable on identical input, but a one-point change in an integer score is enough to move a story across the cut-off. That's a feature of the 1–5 scales, not a coding fault, and the audit JSON makes every change traceable.

### Cost per run

`gpt-6.1-terra` standard rates: US$1.00 per million input tokens, US$5.00 per million output tokens.

| Run | Call 1 (score) in/out | Call 2 (brief) in/out | Total in/out | Cost |
|---|---|---|---|---|
| B | 2,052 / 873 | 1,023 / 1,174 | 3,075 / 2,047 | ≈ US$0.013 |
| C | 2,052 / 894 | 1,036 / 1,238 | 3,088 / 2,132 | ≈ US$0.014 |

Output tokens are about 75% of the cost. A daily run for a year would cost roughly US$5.

### Issues found

1. **"Guardian Australia Business" isn't Australia-focused.** Most of its 7 items in each run were UK stories (Bank of England, UK house prices, North Sea, a UK opinion piece). The feed may be returning global business news. Worth re-checking or replacing.
2. **Scores near the cut-off are fragile.** Integer scores on two 1–5 scales create many ties and small steps. In run A, seven headlines tied at 2.4 and fetch order decided which made the top 8, dropping the Australia Post data sale. In run B, a one-point shift on four Woolworths stories reshaped the brief.
3. **One event can dominate.** Woolworths took 5 (A) and 6 (B, C) of the top 8 slots. Merging kept the brief readable, but left room for only 2–3 other stories.
4. **Categories wobble on borderline items.** 3 of 21 changed on identical input. Mixed-topic live blogs are the worst case.
5. **Scorer language leaks into the brief.** Phrases like "no direct Australian link is stated" read as working notes, not an IC-ready brief.
6. **Shared links across merged items.** One article covering two events was cited under both brief items.
7. **Summaries carry feed boilerplate.** Guardian summaries include "Get our breaking news email, free app or daily news podcast", and the 300-character cap cuts mid-word.

### What worked

- The chain did its job: noise sank to the bottom without extra filtering, and every ranking is traceable in the audit JSON.
- Output was stable on identical input: same top 8, same order, same stories in the brief.
- Passing the scorer's `reason` to the writer gave it enough context to stay faithful, even without the summaries.
- Cost is negligible: about 1.4 US cents per run.

---

## Next steps (v2)

| Change | Fixes |
|---|---|
| Add a tie-breaker (e.g. `market_impact`, then most recent) to the sort | Issue 2 |
| Score each headline 2–3 times and average, or use a finer scale | Issues 2, 4 |
| Group headlines by event before ranking, so one event takes one slot | Issues 3, 6 |
| Re-verify or replace the Guardian feed with an Australia-only source | Issue 1 |
| Tell the brief writer to write for an IC reader, not repeat scoring notes | Issue 5 |
| Strip known boilerplate and cut summaries at a word boundary | Issue 7 |
| Add ASIC media releases (no RSS feed; needs a page scraper) | Coverage |
| Schedule a daily run | Automation |

---

*Built as part of an applied AI portfolio. Briefs summarise publicly available headlines, link to the original sources and are not investment advice. Full article text is not stored or republished.*
