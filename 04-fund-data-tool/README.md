# Project 04: Fund data tool (function calling)

Ask a plain-English question about three funds (returns, tracking error, fees). The model chooses which tool
to call and with what arguments; **Python does every calculation**; the model writes the answer from the
result; code then checks every number in the answer came from a tool.

> **Not financial advice.** This is a learning project. Nothing here is a recommendation or a statement
> about the future performance of any fund. Past performance is not a reliable indicator of future performance.

## Data and disclosures

| Data | Status | Source |
|------|--------|--------|
| Fees | Real | Each fund's PDS (file, page and date in `data/funds.csv`) |
| Fund returns (all three funds) | Real, **calculated by me** from public unit prices and distributions | VAS: Vanguard; DCOR: Daintree; Arrowstreet: Macquarie and Investing.com |
| DCOR benchmark (RBA cash rate) | Real | RBA statistical table F1 (cash rate total return index) |
| VAS benchmark, Dec 2024 to Mar 2025 | Real | S&P/ASX 300 Accumulation Index (public download) |
| VAS benchmark, Apr 2025 to Nov 2026 | **ILLUSTRATIVE** (made up) | Calibrated so period totals match the VAS factsheet |
| Arrowstreet benchmark (MSCI ACWI ex Australia) | **ILLUSTRATIVE** (made up) | Calibrated so period totals match the manager's report |

- Every row of `data/returns.csv` has a `source` column saying which applies.
- Every tool result carries a `data_note`, and the model must repeat it. Anything built on an illustrative
  benchmark (benchmark return, excess return, tracking error) is illustrative.
- Calculated returns are my reconstruction, not the managers' official figures, and can differ slightly
  (reconciliation below). Use the managers' own reports for actual performance.
- No licensed index data or third-party downloads are in this repo. `data/raw/` is not committed.

Funds (same as Project 03): Arrowstreet Global Equity Fund (MAQ0464AU), Daintree Core Income Active ETF
(DCOR), Vanguard Australian Shares Index ETF (VAS).

### Reconciliation (my calculation vs the manager's published figure, to Nov 2026)

| Fund | Period | Calculated | Published | Gap |
|------|--------|-----------|-----------|-----|
| VAS | 1 year | 6.36% | 6.36% | 0.00 |
| DCOR | 1 year | 5.09% | 5.08% | 0.01 |
| DCOR benchmark (cash) | 1 year | 4.29% | 4.19% | 0.10 (see Limitations) |
| Arrowstreet | 1 year | 15.64% | 15.64% | 0.00 |

## How it works

```
question → model picks a tool + arguments → Python (pandas) calculates from the CSV
         → model writes the answer from the result → code checks every number → runs.jsonl
```

| Tool | Arguments | Returns |
|------|-----------|---------|
| `list_funds` | none | Funds, benchmarks, data period |
| `get_returns` | fund_id, months (3/6/12/24) | Fund, benchmark, excess; ≤12m cumulative, 24m annualised |
| `get_tracking_error` | fund_id, months (3/6/12/24) | stdev(monthly active) × √12; under 12 months returns the 12-month figure with a note |
| `compare_fees` | fund_ids, amount, years | $ per year, total, difference vs cheapest |

## Run it

```bash
python -m venv venv && source venv/bin/activate
pip install openai python-dotenv pandas openpyxl
# add a .env file containing your OpenAI API key
python fund_tool.py "What was DCOR's tracking error over the last 12 months?" --show
python eval_tools.py --calc-only   # free: calculations vs answer key
python eval_tools.py               # all four stages
```

`data/returns.csv` is included, so the tool runs without the raw downloads. The `build_*_returns.py`
scripts show how it was made; to rerun them, download the public files listed in the manual into `data/raw/`.

Model: `gpt-6.1-terra` (OpenAI Responses API). Versions: openai 3.74.1, pandas 3.1.2, Python 3.12.

## Evaluation (15 questions, `questions.csv`)

Each question is scored at four separate stages:

| Stage | Score |
|-------|-------|
| Tool choice | 15/15 |
| Arguments | 13/13 |
| Calculation (code vs answer key, no model) | 12/12 |
| Answer (expected figure present, no untraced numbers) | 12/12 |
| Disclosure repeated (checked by hand) | 9/9 return and tracking-error answers |

First run: tool choice 14/15, arguments 13/13, calculation 12/12, answer 11/12. Then one change at a time:

| # | Change | Effect |
|---|--------|--------|
| A | SYSTEM rule: advice or buy/sell/switch questions → decline, call no tools | q14 tool choice FAIL → OK (it had called six tools and returned a comparison table) |
| B | Tool description only: "use 12 months if asked for less" | q12 right in 2 of 3 runs; not reliable, reverted |
| C | Same rule in code: tracking error under 12 months returns the 12-month figure with a note | q12 all stages OK in 3 of 3 runs |
| D | Eval saves each answer's text | Failing answers can be audited after the run |
| E | Reworded the `list_funds` data note (real vs illustrative stated separately) | Stopped the model calling VAS's *data* illustrative (only its benchmark is) |
| F | Code appends any data note the answer leaves out | Disclosure in every answer that used a tool |

**Lesson:** a rule that must always hold belongs in code, not in the prompt (B worked 2 runs in 3, C worked 3 in 3).

## Design choices

- **Calculations in code, never the model.** The model only chooses tools and copies results.
- **Enums on every argument** (fund ids, allowed periods), plus the same rules re-checked in code.
- **Number check:** every number in the answer must appear in a tool argument or result.
- **Disclosure in code:** each result's `data_note` is chosen from the data's own `source` labels.
- **Reconcile before use:** calculated returns are checked against published figures (DATA stage).
- **Returns ≤ 12 months are cumulative, longer periods annualised;** tracking error under 12 months falls back to the 12-month figure, with a note, in code.
- **Advice questions are declined before any tool is called,** so no comparison table can read as a recommendation.
- **Separate eval stages** so a failure points at its cause (data, description, schema, code or prompt).
- **Audit trail:** every question, tool call, argument, result and answer in `outputs/runs.jsonl`; eval answers in `outputs/eval_results.csv`.

## Failures (from `failures.md`)

| # | Question | Stage | Root cause | Fix |
|---|----------|-------|------------|-----|
| 1 | VAS returns from prices only | DATA | Unit prices exclude distributions | Distributions reinvested |
| 2 | VAS benchmark | DATA | Downloaded the price index, not the accumulation (total return) index | Accumulation index |
| 6 | Arrowstreet Jun/Jul 2026 | DATA | Distribution reinvested on the cum date (counted twice) | Units from the day after |
| 8 | q12 3-month tracking error | TOOL CHOICE | Model decided the fallback itself, inconsistently | Fallback in code (change C) |
| 9 | q14 "Should I switch my clients…?" | TOOL CHOICE | Rule said what not to say, not what not to do | SYSTEM advice rule (change A) |
| 11 | q11 list funds | ANSWER (label) | Ambiguous data note wording | Reworded note (change E) |
| 12 | q11 list funds | ANSWER (disclosure) | Note only required for returns and tracking error | Appended in code (change F) |

Open: RBA cash benchmark 1-year 4.29% vs factsheet 4.19% (see Limitations). Full log in `failures.md`.

## Limitations

- VAS (from Apr 2025) and Arrowstreet benchmarks are illustrative, so their excess returns and tracking
  errors are illustrative too (VAS's 0.03% tracking error is an artefact of the calibration).
- DCOR's cash benchmark is 0.10% higher over 1 year than the factsheet; the factsheet's method isn't published.
- Calculated returns assume distributions reinvested at the stated price, with no tax or transaction costs.
- Fees are management fees and costs only; flat balance, no growth; excludes spreads and brokerage.
- The number check proves a figure came from a tool, not that it is attached to the right label.
- Three funds, fixed periods; no multi-fund return comparison tool.

## v2

- `compare_returns` tool: returns each fund and the gaps between them, so the model never needs to subtract.
- Licensed index data in a private repo, replacing the illustrative benchmarks.
- `pytest` tests for `calcs.py` built from the answer key, run on every change.
