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
└── outputs/             # dated briefs + audit JSON
```

## Running it

```bash
cd 02-market-brief
source venv/bin/activate
pip install openai python-dotenv feedparser   # first time only
python check_feeds.py                          # confirm all feeds respond
python market_brief.py                         # last 24h, top 8
python market_brief.py --hours 72 --top 5      # quiet days / Mondays
```

Needs a `.env` file containing `OPENAI_API_KEY=...` (never committed).

**Feeds:** RBA media releases, US Federal Reserve press releases, Guardian Australia Business, ABC Business.
**Model:** `gpt-6.1-terra`.

---

## Evaluation: run of Mon 14 Dec 2026 (24h window)

### What came in

| | Count |
|---|---|
| Headlines fetched | 21 (Guardian AU Business 7, ABC Business 14) |
| RBA / Fed items in window | 0 (no releases in the 24 hours) |
| Headlines scored | 21 of 21: none skipped |
| Sent to the brief writer (top 8) | 8 |
| Items in the final brief | 4 (duplicates merged) |

**Rank score spread:** 3.8 (×2), 3.2, 2.6, 2.4 (×7), 1.6 (×3), 1.4, 1.0 (×6). No headline scored above 3.8; with no central bank or data releases in the window, that's reasonable.

### Results by check

| Check | Result | Notes |
|---|---|---|
| Coverage | ✅ | All 21 ids returned; no "skipped ids" warning |
| Off-topic filtering | ✅ | ABC's local and general stories (gallery opening, island renaming, newsroom dispute, Indian mine rescue) all scored 1/1 and ranked last. The planned category-tag filter isn't needed yet |
| Score sanity | ✅ | Woolworths cyber-attack 3/5, Bank of England expected hike 4/2: defensible calls |
| Category accuracy | ⚠️ | Mostly right. A Guardian "business live" blog was tagged `fx` because its summary mentioned sterling, although its headline is about the Meta outage |
| Duplicate handling | ✅ | 5 Woolworths stories in the top 8 were merged into one brief item with five links, as the brief template instructs |
| Faithfulness | ✅ | Every figure in the brief ($180m, $50,000 a week) appears in a source headline. Context such as "beverage supplier" came from the scorer's `reason` field |
| Invented numbers | ✅ | None found |
| Order kept | ✅ | Brief follows the ranked order |
| Links | ✅ | All links match the source items |
| Consistency (re-run) | ⏳ | Not yet tested |
| Cost | ⏳ | Token counts to be recorded |

### Issues found

1. **"Guardian Australia Business" isn't Australia-focused.** 4 of its 7 items were UK stories (Bank of England, UK house prices, North Sea drillers, a UK opinion piece). The feed URL may be returning global business news. Worth re-checking or replacing.
2. **Ties decide the cut-off arbitrarily.** Seven headlines tied at 2.4. The top 8 took four of them and dropped three, purely on fetch order. One dropped item was the Australia Post data sale (5 million records), arguably more material than produce stories that made the cut. Integer scores on two 1–5 scales create many ties.
3. **Same event, different scores.** Two Meta outage items scored 2/1 and 3/2: the live blog scored higher because its summary also mentioned sterling. Mixed-topic live blogs blur scoring.
4. **Scorer language leaks into the brief.** The brief repeats phrases like "no direct Australian link is stated". Accurate, but it reads as working notes, not an IC-ready brief.
5. **Summaries carry feed boilerplate.** Guardian summaries include "Get our breaking news email, free app or daily news podcast", and the 300-character cap cuts mid-word. Harmless here, but it wastes tokens and adds noise.
6. **One event dominated.** Woolworths took 5 of the top 8 slots. Merging kept the brief readable (4 items), but it left room for only three other stories.

### What worked

- The chain did its job: noise sank to the bottom without any extra filtering, and every ranking is traceable in the audit JSON.
- Passing the scorer's `reason` to the writer gave it enough context to stay faithful, even without the summaries.
- The merge instruction handled heavy duplication cleanly.

---

## Next steps (v2)

| Change | Fixes |
|---|---|
| Add a tie-breaker (e.g. `market_impact`, then most recent) to the sort | Issue 2 |
| Deduplicate or cap stories per event before ranking, so one event can't take most of the top N | Issues 2, 6 |
| Re-verify or replace the Guardian feed with an Australia-only source | Issue 1 |
| Strip known boilerplate and cut summaries at a word boundary | Issue 5 |
| Tell the brief writer not to repeat scoring language; write for an IC reader | Issue 4 |
| Run the consistency check and record token cost per run | Open checks |
| Add the ASIC media releases (no RSS feed; needs a page scraper) | Coverage |
| Schedule a daily run | Automation |

---

*Built as part of an applied AI portfolio. Briefs summarise publicly available headlines, link to the original sources and are not investment advice. Full article text is not stored or republished.*
