"""
Fund document Q&A (RAG): question -> retrieve PDS chunks -> cited answer
Usage:  python ask.py "What is the management fee?" [--k 6] [--source aus_index.pdf] [--show]
Needs:  run ingest.py first; .env file containing OPENAI_API_KEY=sk-...
"""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()

MODEL = "gpt-6.1-terra"
EMBED_MODEL = "text-embedding-3-small"   # must match ingest.py
HERE = Path(__file__).parent
DB_PATH = HERE / "chroma_db"
COLLECTION = "pds"
LOG = HERE / "outputs" / "answers.jsonl"

SYSTEM = """You answer questions about fund Product Disclosure Statements (PDS) for an Australian investment governance team.
Rules:
- Use ONLY the numbered excerpts provided. Never use general knowledge.
- Support every factual statement with at least one citation.
- For each citation, give the excerpt number and copy a short exact quote (under 25 words) from that excerpt.
- Copy quotes character for character. Do not fix spelling, spacing or punctuation.
- If the excerpts do not answer the question, set found to false and say what is missing.
- If excerpts from different funds disagree, say which fund each figure belongs to.
- Neutral tone, no recommendations. Australian spelling."""

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "found": {"type": "boolean"},
        "answer": {"type": "string"},
        "citations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "excerpt": {"type": "integer"},
                    "quote": {"type": "string"},
                },
                "required": ["excerpt", "quote"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["found", "answer", "citations"],
    "additionalProperties": False,
}


# ---------- step 1: retrieve ----------

def embed(text: str) -> list[float]:
    response = client.embeddings.create(model=EMBED_MODEL, input=[text])
    return response.data[0].embedding


def retrieve(question: str, k: int = 6, source: str | None = None) -> list[dict]:
    """The k chunks closest in meaning to the question, numbered from 1."""
    collection = chromadb.PersistentClient(path=str(DB_PATH)).get_collection(COLLECTION)
    result = collection.query(
        query_embeddings=[embed(question)],
        n_results=k,
        where={"source": source} if source else None,
        include=["documents", "metadatas", "distances"],
    )
    hits = []
    rows = zip(result["documents"][0], result["metadatas"][0], result["distances"][0])
    for n, (text, meta, dist) in enumerate(rows, start=1):
        hits.append({"n": n, "source": meta["source"], "page": meta["page"],
                     "distance": round(dist, 3), "text": text})
    return hits


# ---------- step 2: answer ----------

def answer(question: str, hits: list[dict]) -> dict:
    excerpts = "\n\n".join(f"[{h['n']}] {h['source']}, page {h['page']}\n{h['text']}" for h in hits)
    response = client.responses.create(
        model=MODEL,
        instructions=SYSTEM,
        input=f"Question: {question}\n\nExcerpts:\n\n{excerpts}",
        text={"format": {"type": "json_schema", "name": "answer",
                         "schema": ANSWER_SCHEMA, "strict": True}},
    )
    print(f"tokens in/out: {response.usage.input_tokens}/{response.usage.output_tokens}")
    return json.loads(response.output_text)


# ---------- step 3: check citations (code, not the model) ----------

def norm(s: str) -> str:
    """Lower case, straight quotes, single spaces: so small formatting differences don't fail a match."""
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def check_citations(result: dict, hits: list[dict]) -> list[dict]:
    by_n = {h["n"]: h for h in hits}
    checked = []
    for c in result["citations"]:
        h = by_n.get(c["excerpt"])
        verified = h is not None and norm(c["quote"]) in norm(h["text"])
        checked.append({**c,
                        "source": h["source"] if h else "unknown",
                        "page": h["page"] if h else None,
                        "verified": verified})
    return checked


# ---------- pipeline ----------

def main():
    parser = argparse.ArgumentParser(description="Ask a question across the ingested PDS documents.")
    parser.add_argument("question", help="Your question, in quotes")
    parser.add_argument("--k", type=int, default=10, help="Chunks to retrieve (default 6)")
    parser.add_argument("--source", help="Limit to one PDF, e.g. aus_index.pdf")
    parser.add_argument("--show", action="store_true", help="Print the retrieved chunks")
    args = parser.parse_args()

    hits = retrieve(args.question, args.k, args.source)
    if args.show:
        print("Retrieved chunks:")
        for h in hits:
            print(f"  [{h['n']}] {h['source']} p.{h['page']}  distance {h['distance']}")
            print(f"      {h['text'][:200]}...")

    result = answer(args.question, hits)
    citations = check_citations(result, hits)

    print("\n" + result["answer"])
    if not result["found"]:
        print("(Not found in the retrieved excerpts.)")
    print("\nSources:")
    for c in citations:
        mark = "OK" if c["verified"] else "CHECK: quote not found in excerpt"
        print(f"  {c['source']} p.{c['page']}  \"{c['quote']}\"  [{mark}]")

    LOG.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "question": args.question,
        "model": MODEL,
        "k": args.k,
        "source_filter": args.source,
        "retrieved": [{key: h[key] for key in ("n", "source", "page", "distance")} for h in hits],
        "found": result["found"],
        "answer": result["answer"],
        "citations": citations,
    }
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()