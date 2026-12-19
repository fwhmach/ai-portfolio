# 03 · Fund Document Q&A (RAG with page citations)

Ask a plain-English question across a set of fund Product Disclosure Statements (PDS) and get an answer that cites the **file and page** for every claim. Each quoted citation is then **checked in code** against the source text.

Built by hand (no LangChain or LlamaIndex) so every step of retrieval-augmented generation is visible and testable.

```txt
$ python ask.py "Does the Arrowstreet Global Equity Fund charge a performance fee?"

No. The Arrowstreet Global Equity Fund's PDS says performance fees are not applicable
to the Fund or its underlying funds. [1]

Sources:
  arrowstreet.pdf p.6  "Performance fees ... Fund – Not applicable Underlying funds – Not applicable"  [OK]
```

---

## Why

In investment governance (APL reviews, IC papers) an answer about a fund is only usable if it can be traced to the disclosure document. This project treats that as the requirement:

- **Every claim cites a file and page.**
- **Quotes are verified in code**, not trusted from the model.
- **"Not found" beats a guess**: the model must say what's missing.
- **Every question is logged** (question, settings, evidence, answer, check result) as an audit trail.

---

## Documents

Three funds, chosen so retrieval has to tell them apart. Two use a short-form PDS, so their incorporated-by-reference booklets are included.

| File | Document | Fund(s) | Dated | Pages |
|---|---|---|---|---|
| `arrowstreet.pdf` | PDS (short form) | Arrowstreet Global Equity Fund (MAQ0464AU) | 25 Nov 2026 | 8 |
| `arrowstreet_ib.pdf` | Information Booklet | Macquarie Asset Management, ~60 funds | 27 Nov 2026 | 46 |
| `daintree.pdf` | PDS (short form) | Daintree Core Income Trust (WPC1963AU) | 26 Aug 2023 | 8 |
| `daintree_aib.pdf` | Additional Information Booklet | 3 Daintree trusts | 25 Nov 2025 | 15 |
| `vanguard_australia.pdf` | PDS | Vanguard Australian Shares ETFs (VAS, VHY, VAP, VLC, VSO) | 1 Sep 2026 | 38 |

The PDFs are **not included** (fund managers' copyright). Download them from the managers' websites (macquarie.com/mam/pds, daintreecapital.com.au, vanguard.com.au) into `data/pds/` using the file names above.

**Notes from checking the documents:**

- Daintree's PDS is dated 2023 but is current: the 2025 booklet lists it as the PDS in force.
- The Macquarie booklet describes a 15.375% performance fee for a *different* fund (Arrowstreet Global Equity **No. 1** Fund). The fund tested here has none: a deliberate trap.
- The Daintree booklet covers three trusts with different fees; the Vanguard PDS covers five ETFs with five fee tables.
- Vanguard's physical PDF pages are one higher than its printed footers. Citations use physical pages.

---

## How it works

```txt
INGEST (ingest.py, run once)
  PDFs ──pypdf──► text per page ──► 2,000-char chunks (300 overlap, never crossing a page)
       ──► OpenAI embeddings ──► Chroma (local vector database) with {source, page}

ASK (ask.py, per question)
  question ──► embedding ──► Chroma: 10 nearest chunks
           ──► model answers from those excerpts only, strict JSON: {found, answer, citations[excerpt, quote]}
           ──► Python checks each quote is really in the cited excerpt ──► [OK] / [CHECK]
           ──► appended to outputs/answers.jsonl
```

### Design choices

| Choice | Why |
|---|---|
| Chunks never cross a page boundary | Every citation points to exactly one page |
| The model cites an **excerpt number**, not a page | It can only point at what it was given; code turns the number into file + page |
| Quote verification in code | Proves the quoted words are on the cited page; the model's word isn't taken for it |
| `found` true/false in the schema | Refusals can be counted, not parsed from text |
| System rules: excerpts only, exact quotes, say which fund each figure belongs to | Blocks general-knowledge answers, quote "tidying" and fund mixing |
| JSON Lines audit log | One self-contained record per question; append-only |

**What the quote check proves, and what it doesn't:** it proves the quote exists on the cited page. It doesn't prove the quote supports the sentence it's attached to. That stays a human check. *Code verifies provenance; people verify reasoning.*

---

## Setup and usage

```bash
cd 03-fund-rag
/opt/homebrew/bin/python3.12 -m venv venv
source venv/bin/activate
pip install openai python-dotenv pypdf chromadb fonttools
# .env containing OPENAI_API_KEY=sk-...
# PDFs in data/pds/ (see Documents)

python ingest.py                     # build the vector database (add --reset after changing chunk settings)
python ask.py "Your question"        # add --show to print retrieved chunks, --source file.pdf to filter
python eval_retrieval.py             # retrieval hit rate against questions.csv
```

Models: `gpt-6.1-terra` (answers), `text-embedding-3-small` (embeddings).

---

## Evaluation

Two separate measures, because they fail differently:

- **Retrieval hit rate:** is the expected page anywhere in the top k chunks? (`eval_retrieval.py`, 18 questions)
- **Answer accuracy:** is the answer right, with verified citations? (`ask.py`, checked by hand)

### Retrieval: chunk size and k

Raw = exact match to the answer key. Adjusted = also accepts a valid alternative page (the same fact appears on more than one page).

| Chunks / overlap | Chunks stored | @k=3 (raw · adj) | @k=6 (raw · adj) | @k=10 (raw · adj) |
|---|---|---|---|---|
| 600 / 100 | 1,097 | 62% · 85% | 62% · 85% | 85% · 85% |
| 1,200 / 200 | 577 | 62% · 85% | 62% · 85% | 85% · 85% |
| **2,000 / 300** | **356** | 62% · 77% | 77% · 77% | **100% · 100%** |

With 5 Vanguard questions added: **18/18 = 100% at k=10** (2,000 / 300).

**Chosen setting: 2,000 / 300 chunks, k = 10.**

- The only setting that reached every expected page, and the only one that fixed a real answer failure (the performance-fee question).
- Bigger chunks reduce the weight of repeated page headers ("Daintree Core Income Trust | PDS"), which were pulling questions towards the wrong pages.
- Cost: ~4,000 tokens in per question (vs ~1,800 at 1,200 / k=6). Still cents per question.
- Smaller chunks (600) didn't help and added duplicates: several chunks from one page crowding the top k.

### Answers (2,000 / 300, k = 10)

| Check | Result |
|---|---|
| Correctness (13 questions) | **10/13**. All 3 misses are honest "not found". **No wrong answers** |
| Citations verified | **38/38** quotes found in the cited excerpt |
| Unanswerable questions (crypto exposure, CEO, last year's return) | **3/3** correctly "not found" |
| Performance-fee trap | Correct ("No"), even though the 15.375% No. 1 Fund chunk was retrieved twice |
| Fund mixing: Vanguard High Yield ETF (5 fee tables in one PDF) | Correct: 0.25%, not the Index ETF's 0.07% |
| Fund mixing: three-fund comparison | Partial: Arrowstreet and Vanguard correct, Daintree not retrieved; flagged `found: false` |
| Page accuracy | Cited pages match the physical PDF pages |
| Cost | ~3,750–4,150 tokens in, 60–540 out per question |

### Key finding: a 100% hit rate still left answers missing

Three questions scored a retrieval HIT but answered "not found". Diagnosis:

1. Checked each retrieved chunk for the answer's figure (`'80%' in chunk_text`): **all False**. The model didn't miss it; it never saw it.
2. Searched every stored chunk for the figure (Chroma `where_document` `$contains`): found in a **later chunk of the same page** (e.g. `daintree_aib-p5-c2`, `daintree-p2-c3`) that ranked below 10th.

**Cause:** a page covers several topics. The retrieved chunk mentions the topic ("minimum", "illiquid"); the figure sits in a sibling chunk. No chunk size tried (600 / 1,200 / 2,000) and no k up to 10 fixed it.

**Lesson:** page-level retrieval metrics overstate quality. Check them against answers.

---

## Failures log

Full log: [`failures.md`](failures.md). Summary:

| # | Question | Stage | Status |
|---|---|---|---|
| 1 | Arrowstreet performance fee | CHUNK: label and value split across chunks | **Closed** (2,000 / 300, k=10) |
| 2 | Daintree minimum investment | CHUNK: figure in sibling chunk | Open: small-to-big |
| 3 | Daintree illiquid definition | CHUNK: figure in sibling chunk | Open: small-to-big |
| 4 | Arrowstreet minimum investment | CHUNK: figure in sibling chunk | Open: small-to-big |
| 5 | Three-fund fee comparison | RETRIEVE: one blended search for three funds | Open: one search per fund |

---

## Limitations

- Fixed-size character chunks can cut mid-word and split tables.
- Semantic search is weak on exact figures and codes (e.g. "$25,000", APIR codes).
- Multi-fund questions share one search, so one fund can crowd out another.
- PDF tables extract as flat text; row labels and values can separate.
- The answer key is 18 questions, written by me: enough to compare settings, not a full benchmark.

## Next (v2)

1. **Small-to-big retrieval:** search with chunks, send the model the whole page of each retrieved chunk. Expected to close #2–#4.
2. **One search per fund** for comparison questions (query routing). Closes #5; a first step towards Project 05.
3. Allow several valid pages per question in the answer key.
4. Hybrid keyword + semantic search for figures and codes.
5. Strip repeated page headers before embedding.
6. Do comparison arithmetic in code, not the model.

---

## Files

| File | Purpose |
|---|---|
| `ingest.py` | PDFs → chunks → embeddings → Chroma |
| `ask.py` | Question → retrieve → cited answer → quote check → log |
| `eval_retrieval.py` | Retrieval hit rate against `questions.csv` |
| `questions.csv` | 18 test questions with expected file and page |
| `failures.md` | Failures log: what broke, which stage, root cause, fix |
| `outputs/answers.jsonl` | Audit log of every question asked |
