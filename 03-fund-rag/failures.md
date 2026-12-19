# Failures log: Project 03 (Fund Document Q&A)

Stages: INGEST (PDF text) · CHUNK · RETRIEVE · ANSWER · CITE

| # | Date | Question | What went wrong | Stage | Root cause | Fix / status |
|---|------|----------|-----------------|-------|------------|--------------|
| 1 | 18 Dec 2026 | Does the Arrowstreet Global Equity Fund charge a performance fee? | Answered "not found"; correct answer is no (PDS p.6) | CHUNK | Fixed 1,200-char cut split "Performance fees" from "Not applicable"; p6-c1 not in top 6 | CLOSED: 2,000/300 chunks + k=10 answers "No" with [OK]; resisted the 15.375% No. 1 Fund chunk retrieved at [2] and [5] |
| 2 | 18 Dec 2026 | What is the minimum initial investment for the Daintree Core Income Trust? | Answered "not found" though PDS p.2 was retrieved | CHUNK | "25,000" only in daintree-p2-c3 (4th chunk of p.2), never in top 10. Not fixed by k or chunk size (600 / 1,200 / 2,000) | Open: small-to-big retrieval |
| 3 | 18 Dec 2026 | When is a Daintree trust considered illiquid? | Answered "not found" though AIB p.5 was retrieved | CHUNK | "80% liquid" only in daintree_aib-p5-c2 (3rd chunk of p.5); retrieved chunk mentions illiquid but not the definition | Open: small-to-big retrieval |
| 4 | 18 Dec 2026 | What is the minimum initial investment for the Arrowstreet fund? | Answered "not found" at 2,000/300 though p.2 was retrieved; a HIT at 600 and 1,200 | CHUNK | All 10 retrieved chunks lack "5,000", including a p.2 chunk at [7]. Same sibling-chunk cause as #2 | Open: small-to-big retrieval |
| 5 | 18 Dec 2026 | Compare the management fees and costs of the Arrowstreet, Daintree and Vanguard funds. | Arrowstreet and Vanguard correct; Daintree missing (found=false) | RETRIEVE | One question about three funds = one blended embedding; 10 slots went to Arrowstreet and Vanguard chunks. No mixing, correctly flagged | Open: one search per fund (query routing, Project 05) |