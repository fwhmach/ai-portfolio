"""
Retrieval test: is the expected page in the top k chunks?
Usage:  python eval_retrieval.py [--k 6] [--file questions.csv]
"""
import argparse
import csv
from pathlib import Path

from ask import retrieve


def main():
    parser = argparse.ArgumentParser(description="Retrieval hit rate against questions.csv.")
    parser.add_argument("--k", type=int, default=10, help="Chunks retrieved per question")
    parser.add_argument("--file", type=Path, default=Path("questions.csv"), help="Test questions")
    args = parser.parse_args()

    with args.file.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    hit_count = 0
    for row in rows:
        hits = retrieve(row["question"], args.k)
        got = [(h["source"], h["page"]) for h in hits]
        hit = (row["source"], int(row["expected_page"])) in got
        hit_count += hit
        print(f"{'HIT ' if hit else 'MISS'}  {row['source']} p.{row['expected_page']:>3}  {row['question']}")
        if not hit:
            print(f"      got: {got}")

    print(f"\nHit rate @k={args.k}: {hit_count}/{len(rows)} = {hit_count / len(rows):.0%}")


if __name__ == "__main__":
    main()