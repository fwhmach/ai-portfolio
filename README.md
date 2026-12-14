# AI Portfolio — Applied AI for Investment Research & Governance

I'm an investment research analyst working in investment governance (approved product lists, SMA/MDA oversight, investment committee support) in Australian wealth management. This portfolio applies large language models to the kind of work I do every day — and tests the output the way a governance process would.

Every project is built on **public data only** and evaluated against its source documents, not just run once.

## Projects

| # | Project | What it does | Skills shown | Status |
|---|---|---|---|---|
| 01 | [Fund Factsheet Summariser](01-factsheet-summariser/) | Turns a fund factsheet PDF into a fixed-template JSON summary (fees, FUM, returns, holdings, risks), with field-by-field evaluation | LLM API, system prompts, structured output (strict JSON schema), evaluation | ✅ Complete |
| 02 | [Market Brief Generator](02-market-brief/) | Pulls public RSS headlines, scores them with an LLM, ranks them in code and writes a ranked daily market brief with an audit trail; tested for consistency and cost | Chaining calls, prompt templates, structured output, RSS parsing, consistency testing | ✅ Complete |
| 03 | Fund Document Q&A (RAG) | Answers questions across PDS documents with page citations | Chunking, embeddings, vector search, citations | 🔜 Planned |
| 04 | Fund Data Tool | Compares returns, tracking error and fees from fund data, with the model choosing which tool to call | Function calling, tool use | 🔜 Planned |
| 05 | APL Comparison Agent | Combines 03 and 04 to produce a sourced fund comparison memo | Agents, routing, multi-step workflows | 🔜 Planned |

## Approach

- **Evaluate, don't just run.** Each project checks model output against the source and records where it's right, wrong or ambiguous.
- **Extract with the model, calculate with code.** Language models read documents well; numbers, rankings and comparisons are computed in Python so they can be verified.
- **Keep an audit trail.** Intermediate results are saved, so every output can be traced back to the inputs and judgments behind it.
- **Governance mindset.** Nulls over guesses, no recommendations, and the failure cases written up as clearly as the successes.

## Stack

Python 3.12 · OpenAI Responses API · strict JSON schema · prompt templates (`string.Template`) · feedparser · python-dotenv · Git & GitHub · VS Code

## About

Built as part of a self-directed program in applied AI. Feedback welcome.
