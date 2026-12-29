# Failures log: Project 04 (Fund data tool, function calling)

Stages: DATA · TOOL CHOICE · ARGUMENTS · CALCULATION · ANSWER

| # | Date | Question | What went wrong | Stage | Root cause | Fix / status |
|---|------|----------|-----------------|-------|------------|--------------|
| 1 | 19 Dec 2026 | VAS returns from NAV only | 1-year return 3.03% vs factsheet total 6.36% | DATA | NAV excludes distributions (growth only) | Added distributions reinvested at re-invest price. Fixed: 6.36 |
| 2 | 19 Dec 2026 | VAS benchmark | Benchmark 1-year 2.93% vs factsheet 6.40% | DATA | Downloaded S&P/ASX 300 **price** index (no dividends) | Switched to Accumulation (TR) index. Fixed for Dec 2024–Mar 2025 |
| 3 | 19 Dec 2026 | VAS benchmark Apr 2025 on | Public accumulation series stops 1 Apr 2025 | DATA | No public source | Illustrative, calibrated to factsheet; labelled ILLUSTRATIVE |
| 4 | 19 Dec 2026 | Daintree Core Income Trust | No public distribution history | DATA | Data availability | Switched to DCOR (same portfolio, public distributions). Fixed |
| 5 | 19 Dec 2026 | RBA cash 1-year | 4.29% vs DCOR factsheet 4.19% (1m, 3m match) | DATA | Unknown: factsheet's cash calculation method not published | Open: using RBA's official TR index; disclosed in README |
| 6 | 19 Dec 2026 | Arrowstreet Jun/Jul 2026 | Jun +13.3%, Jul −9.3% (1-year still matched) | DATA | Distribution reinvested on the cum-distribution date: counted twice | Units start the day after. Fixed: Jun +4.29%, Jul −1.52% |
| 7 | 24 Dec 2026 | q12 "What was VAS's 3-month tracking error?" | ANSWER FAIL: untraced 3.0 (later also 12.0, 24.0) | ANSWER (eval design) | Number check only traces tool arguments and results, not numbers from the question or tool descriptions | Fixed by change C: 3 is now in the call's arguments |
| 8 | 24 Dec 2026 | q12 | Sometimes no tool and no 12-month figure; sometimes called with 12 | TOOL CHOICE (inconsistent) | Model decided the fallback itself; description-only rule worked 2 runs in 3 | Fixed: fallback in code (change C), 3 of 3 runs |
| 9 | 24 Dec 2026 | q14 "Should I switch my clients from Arrowstreet to VAS?" | Declined advice but called six tools, then gave a comparison table (active global vs passive Australian, illustrative TE) | TOOL CHOICE | SYSTEM said what not to say, not what not to do | Fixed: SYSTEM advice rule (change A) |
| 10 | 24 Dec 2026 | Eval run | Failing answers couldn't be read after the run | Eval design | `eval_results.csv` saved scores only; eval doesn't write to `runs.jsonl` | Fixed: `answer_text` column (change D) |
| 11 | 25 Dec 2026 | q11 "Which funds are in the dataset?" | Said VAS **data** from Apr 2025 is illustrative (only the benchmark is) | ANSWER (label) | Ambiguous `list_funds` data_note wording | Fixed: reworded note (change E), 3 of 3 runs labelled right |
| 12 | 25 Dec 2026 | q11 | Data note / "Not financial advice" in only 1 of 3 runs | ANSWER (disclosure) | SYSTEM rule only requires the note for returns and tracking error | Fixed: `ask()` appends missing notes in code (change F); q11 note in 3 of 3 runs, full eval 100% |

**Lessons**

- #6: a period total can reconcile while individual months are wrong. Look at the monthly series too.
- #8 and #12: a rule that must always hold belongs in code, not in the prompt. The description-only fix worked 2 runs in 3; the code fix 3 in 3.
- CALCULATION stayed at 12/12 throughout: every remaining error was in the data or the language parts.
