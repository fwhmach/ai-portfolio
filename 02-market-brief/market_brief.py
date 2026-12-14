"""
Market brief generator (OpenAI): RSS headlines -> score -> rank -> brief
Usage:  python market_brief.py [--hours 24] [--top 8] [--out outputs/brief.md]
Needs:  pip install openai python-dotenv feedparser
        .env file containing OPENAI_API_KEY=sk-...
"""
import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from string import Template
from zoneinfo import ZoneInfo

import feedparser
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()

MODEL = "gpt-6.1-terra"
PROMPTS = Path(__file__).parent / "prompts"
MELB = ZoneInfo("Australia/Melbourne")

FEEDS = {
    "RBA": "https://www.rba.gov.au/rss/rss-cb-media-releases.xml",
    "Federal Reserve": "https://www.federalreserve.gov/feeds/press_all.xml",
    "Guardian AU Business": "https://www.theguardian.com/au/business/rss",
    "ABC Business": "https://www.abc.net.au/news/feed/51892/rss.xml",
    # "ASIC": "",  # no public RSS found; see v2 ideas (scrape the media releases page)
}

# Ranking rule lives in code, not the prompt: visible, testable, changeable.
WEIGHTS = {"market_impact": 0.6, "au_relevance": 0.4}

CATEGORIES = ["rates", "macro", "equities", "fixed_income", "fx",
              "commodities", "crypto", "regulation", "company", "other"]

SCORE_SCHEMA = {
    "type": "object",
    "properties": {
        "scores": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "category": {"type": "string", "enum": CATEGORIES},
                    "market_impact": {"type": "integer"},
                    "au_relevance": {"type": "integer"},
                    "reason": {"type": "string"},
                },
                "required": ["id", "category", "market_impact", "au_relevance", "reason"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["scores"],
    "additionalProperties": False,
}


# ---------- helpers ----------

def render(name: str, **values) -> str:
    """Load prompts/<name>.txt and fill its $slots."""
    text = (PROMPTS / f"{name}.txt").read_text(encoding="utf-8")
    return Template(text).substitute(**values)


def call(prompt: str, schema: dict | None = None) -> str:
    """One OpenAI call. With a schema: strict JSON. Without: free text."""
    extra = {}
    if schema:
        extra["text"] = {"format": {
            "type": "json_schema", "name": "scores", "schema": schema, "strict": True,
        }}
    response = client.responses.create(
        model=MODEL,
        instructions=render("system"),
        input=prompt,
        **extra,
    )
    print(f"        tokens in/out: {response.usage.input_tokens}/{response.usage.output_tokens}")
    return response.output_text


def clamp(n: int, lo: int = 1, hi: int = 5) -> int:
    return max(lo, min(hi, n))


# ---------- step 1: fetch ----------

def fetch_headlines(hours: int) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    items = []
    for source, url in FEEDS.items():
        feed = feedparser.parse(url)
        if not feed.entries:
            print(f"        ! no entries from {source} ({feed.get('bozo_exception', 'empty feed')})")
            continue
        for e in feed.entries:
            t = e.get("published_parsed") or e.get("updated_parsed")
            if not t:
                continue
            published = datetime(*t[:6], tzinfo=timezone.utc)
            if published < cutoff:
                continue
            summary = re.sub(r"<[^>]+>", "", e.get("summary", "")).strip()
            items.append({
                "id": len(items),
                "source": source,
                "title": e.get("title", "").strip(),
                "summary": summary[:300],
                "published": published.isoformat(),
                "link": e.get("link", ""),
            })
    return items


# ---------- step 2: score (LLM call 1) + rank (code) ----------

def score_and_rank(items: list[dict]) -> list[dict]:
    slim = [{k: i[k] for k in ("id", "source", "title", "summary")} for i in items]
    prompt = render("score", headlines=json.dumps(slim, ensure_ascii=False, indent=1))
    scores = json.loads(call(prompt, SCORE_SCHEMA))["scores"]

    by_id = {s["id"]: s for s in scores}
    missing = [i["id"] for i in items if i["id"] not in by_id]
    if missing:
        print(f"        ! model skipped ids: {missing}")

    ranked = []
    for item in items:
        s = by_id.get(item["id"])
        if not s:
            continue
        impact, au = clamp(s["market_impact"]), clamp(s["au_relevance"])
        rank_score = WEIGHTS["market_impact"] * impact + WEIGHTS["au_relevance"] * au
        ranked.append({**item, **s, "market_impact": impact, "au_relevance": au,
                       "rank_score": round(rank_score, 2)})
    return sorted(ranked, key=lambda x: x["rank_score"], reverse=True)


# ---------- step 3: write (LLM call 2) ----------

def write_brief(top: list[dict], date_str: str) -> str:
    slim = [{k: t[k] for k in ("title", "source", "category", "reason", "link")} for t in top]
    prompt = render("brief", date=date_str,
                    headlines=json.dumps(slim, ensure_ascii=False, indent=1))
    return call(prompt)


# ---------- pipeline ----------

def main():
    now = datetime.now(MELB)
    parser = argparse.ArgumentParser(description="Ranked daily market brief from RSS headlines.")
    parser.add_argument("--hours", type=int, default=24, help="Look-back window (default 24)")
    parser.add_argument("--top", type=int, default=8, help="Headlines in the brief (default 8)")
    parser.add_argument("--out", type=Path,
                        default=Path(f"outputs/brief_{now:%Y-%m-%d}.md"), help="Output .md path")
    args = parser.parse_args()

    print("Step 1  fetching headlines")
    items = fetch_headlines(args.hours)
    print(f"        {len(items)} headlines in the last {args.hours}h")
    if not items:
        parser.exit(message="No headlines found. Try --hours 72.\n")

    print("Step 2  scoring (call 1) and ranking (code)")
    ranked = score_and_rank(items)

    print("Step 3  writing brief (call 2)")
    brief = write_brief(ranked[: args.top], f"{now:%a %d %b %Y}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(brief, encoding="utf-8")
    audit = args.out.with_suffix(".json")
    audit.write_text(json.dumps(ranked, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n" + brief)
    print(f"\nSaved {args.out} and {audit}")


if __name__ == "__main__":
    main()