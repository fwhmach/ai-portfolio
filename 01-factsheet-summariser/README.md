# 01 – Fund Factsheet Summariser

> Turn a fund factsheet PDF into a fixed-template JSON summary in under a minute, for a fraction of a cent.

## Problem
In investment governance, analysts repeatedly pull the same fields out of fund factsheets — fees, FUM, returns, benchmark, top holdings, risks — to feed approved product list (APL) reviews and investment committee packs. It's manual, slow, and easy to mis-key.

## Solution
A Python command-line tool that sends a factsheet PDF to the OpenAI API and returns a **fixed-template JSON summary**.

Design choices driven by governance use:
- **Strict JSON schema** — every output has the same fields in the same shape, so results can be compared, stored or loaded into a spreadsheet.
- **No guessing** — if a field isn't in the document, it comes back as `null`. In governance work a blank is safer than a wrong number.
- **Neutral summary** — 3 sentences max, no recommendations.
- **Model in one variable** — `MODEL` at the top of the script, so switching or upgrading models is a one-line change.

## How it works
```
factsheet.pdf ──► base64 ──► OpenAI Responses API (gpt-6.1-terra)
                              + system prompt (extraction rules)
                              + strict JSON schema (the template)
                         ──► validated JSON ──► outputs/*.json
```

## What it demonstrates
- OpenAI Responses API with native PDF input
- System prompt design for factual extraction
- Structured output via strict JSON schema (`strict: true`)
- Secure key handling (`.env` + `.gitignore`)
- Token usage tracking for cost awareness
- Field-by-field evaluation against source documents

## Run it
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install openai python-dotenv
# create a .env file containing: OPENAI_API_KEY=sk-...
python factsheet_summariser.py samples/your_factsheet.pdf --out outputs/your_factsheet.json
```
Factsheet PDFs are not included (publisher copyright). Download any public factsheet into `samples/`.

## Sample output (trimmed)
Arrowstreet Global Equity Fund, factsheet as at 31 Oct 2026:
```json
{
  "fund_name": "Arrowstreet Global Equity Fund",
  "manager": "Arrowstreet Capital, Limited Partnership",
  "apir_code": "MAQ0464AU",
  "asset_class": "Global equity",
  "benchmark": "MSCI All Country World ex Australia Index, in Australian dollars unhedged with net dividends reinvested",
  "inception_date": "2006-12-18",
  "fum_aud_m": 12282.3,
  "management_fee_pct": 1.28,
  "performance_fee": null,
  "returns_pct": { "1y": 13.64, "3y_pa": 21.48, "5y_pa": 15.55, "since_inception_pa": 11.08 },
  "key_risks": ["Possible delays in repayment and loss of income and principal invested", "..."],
  "analyst_summary": "Arrowstreet uses a quantitative, benchmark-aware approach ... The fund returned 13.64% net over the year to 31 October 2026, compared with 4.50% for its benchmark. ..."
}
```

| Factsheet | Tokens in / out |
|---|---|
| Vanguard International Shares Index Fund (2 pages) | 8.2k / 0.5k |
| Arrowstreet Global Equity Fund (4 pages) | 11.1k / 0.5k |

## Evaluation
Tested on 2 public factsheets as at 31 Oct 2026 — one passive (Vanguard International Shares Index Fund) and one active quant (Arrowstreet Global Equity Fund, Macquarie Professional Series) — and checked field by field against the source PDFs.

| Field | Vanguard | Arrowstreet | Notes |
|---|---|---|---|
| Fund name / APIR | ✅ | ✅ | |
| Manager | ⚠️ null | ✅ | Vanguard's factsheet names Vanguard Investments Australia only as product issuer. Null is defensible, but the schema doesn't define "manager" vs "issuer" |
| Inception / as-at date | ✅ | ✅ | Returned in ISO format (`2006-12-18`), though the schema doesn't require one |
| Benchmark | ✅ | ✅ | |
| Investment objective | ✅ | ✅ | Arrowstreet's was shortened to "exceeds the benchmark"; the benchmark itself is in its own field |
| Management fee | ✅ 0.18% | ✅ 1.28% | Headline management fee, not total costs |
| Performance fee | ✅ null | ✅ null | Not stated on either factsheet, so null is correct |
| FUM | ⚠️ $59,479.0m | ✅ $12,282.3m | Vanguard shows total fund ($59,479.0m) *and* wholesale class ($33,261.9m). The model took total fund and mentioned both in the summary — but the schema doesn't say which is wanted |
| Returns | ✅ net | ✅ net | Correctly used Vanguard's "fund total" and Arrowstreet's "net" columns over gross — but the schema doesn't require a basis |
| Top holdings | ✅ | ✅ | |
| Asset class | ✅ International shares | ✅ Global equity | Correct, but inferred from the benchmark despite the "never infer" rule |
| Key risks | ✅ | ❌ | Vanguard: genuine unhedged currency risk. Arrowstreet has no risk section, so the model filled the field from the legal disclaimer text |
| Analyst summary | ✅ | ✅ | Accurate. The one comparison made (13.64% net vs 4.50% benchmark, 1 year) checks out |

**Result:** every stated fact the schema asked for unambiguously was extracted correctly. All the weak points trace back to the design, not the extraction: fields the schema leaves ambiguous, a field the document can't fill, and a prompt rule the model didn't strictly follow.

**Issues found**
1. **Ambiguous schema fields** — no `returns_basis` (net/gross), no FUM level (fund vs share class), no definition of "manager", no date format. The answers were right, but by the model's choice, not by design.
2. **Fields the document can't fill get filled anyway** — with no risk section, the model returned legal disclaimers instead of an empty list.
3. **Prompt rules aren't guarantees** — the model inferred asset class despite "never infer". The result was correct, but it shows instructions are followed loosely, which matters if a rule is there for compliance reasons.
4. **Free-text comparisons are unverified** — the summary's return comparison was correct here, but nothing in the pipeline checks numbers written in prose.

## What I learned
- **The schema is the spec.** Every ambiguity in the schema is a decision left to the model. "Returns" and "FUM" each mean two different things on a real factsheet, so field definitions need to be as precise as a data dictionary.
- **Extract with the LLM, calculate with code.** Pulling stated facts was reliable. Anything comparative — over/underweights, excess returns — should be computed in Python from extracted numbers, not written by the model, so it can be verified.
- **A field invites an answer.** If you ask for key risks and the document has none, the model will find something. Fields should only ask for what the document contains, or explicitly allow an empty result.
- **Rules need checks, not just instructions.** The model bent the "never infer" rule (helpfully, this time). Anything that must hold for governance needs a code-level check or an evaluation step, not only a line in the prompt.
- **Cost and speed are a non-issue at this scale.** ~8–12k tokens per factsheet, a fraction of a cent each — the constraint is accuracy and review, not price.

## Next steps
- [ ] v2 schema: `returns_basis` (net/gross), `fum_level` (fund/class), `issuer` vs `manager`, a fixed date format, and sector/region weights for fund and benchmark
- [ ] Compute active weights and excess returns in Python, and generate the summary from computed numbers
- [ ] Narrow the inference rule (infer only from named evidence such as the benchmark, and say so); allow empty `key_risks`
- [ ] Validate inputs (file exists, is a PDF) and add timeouts/retries for network errors
- [ ] Re-run v1 vs v2 on the same factsheets and expand to 5+
- [ ] Compare models on cost vs accuracy
- [ ] Batch a whole folder and export to Excel
