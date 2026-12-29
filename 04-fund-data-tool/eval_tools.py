"""
Function-calling eval: scores each question at four stages.
  TOOL CHOICE  did the model call the expected tool?
  ARGUMENTS    did it pass the expected arguments?
  CALCULATION  does Python's result match the answer key? (no model needed)
  ANSWER       does the final answer contain the expected figure?
Usage:  python eval_tools.py [--calc-only] [--only q01,q05] [--file questions.csv]
"""
import argparse
import csv
from pathlib import Path

from fund_tool import TOOL_FUNCTIONS, ask, check_numbers, numbers_in

HERE = Path(__file__).parent
RESULTS = HERE / "outputs" / "eval_results.csv"


def parse_args_text(text: str) -> dict:
    """'fund_ids=arrowstreet|vas;amount=50000;years=10' -> {'fund_ids': [...], 'amount': 50000, 'years': 10}"""
    args = {}
    for pair in filter(None, text.split(";")):
        key, value = pair.split("=")
        if "|" in value or key == "fund_ids":
            args[key] = value.split("|")
        elif value.replace(".", "").isdigit():
            args[key] = float(value) if "." in value else int(value)
        else:
            args[key] = value
    return args


def same_args(actual: dict, expected: dict) -> bool:
    """Same keys and values; lists compared ignoring order."""
    if actual.keys() != expected.keys():
        return False
    for key, value in expected.items():
        got = actual[key]
        if isinstance(value, list):
            if sorted(got) != sorted(value):
                return False
        elif got != value:
            return False
    return True


def pick(result: dict, key: str):
    """'tracking_error_pct_pa' -> result[key]; 'vas.annual_fee_aud' -> that fund's row in result['funds']."""
    if "." in key:
        fund_id, field = key.split(".")
        row = next(r for r in result["funds"] if r["fund_id"] == fund_id)
        return row[field]
    return result[key]


def mark(ok) -> str:
    return "-" if ok is None else ("OK" if ok else "FAIL")


def main():
    parser = argparse.ArgumentParser(description="Score tool choice, arguments, calculation and answer.")
    parser.add_argument("--calc-only", action="store_true", help="Check calculations only (no API calls)")
    parser.add_argument("--only", help="Comma-separated ids to run, e.g. q01,q05")
    parser.add_argument("--file", type=Path, default=HERE / "questions.csv", help="Test questions")
    args = parser.parse_args()

    with args.file.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if args.only:
        rows = [r for r in rows if r["id"] in args.only.split(",")]

    results = []
    for row in rows:
        expected_args = parse_args_text(row["expected_args"])
        out = {"id": row["id"], "tool": None, "args": None, "calc": None, "answer": None,
                    "untraced": "", "called": "", "first_fail": "-", "answer_text": ""}

        # CALCULATION: run the expected tool with the expected arguments; compare with the answer key
        if row["expected_key"]:
            result = TOOL_FUNCTIONS[row["expected_tool"]](**expected_args)
            out["calc"] = abs(pick(result, row["expected_key"]) - float(row["expected_value"])) < 0.005

        if not args.calc_only:
            run = ask(row["question"])
            called = [c["name"] for c in run["calls"]]
            out["called"] = " ".join(called) or "none"
            out["answer_text"] = run["answer"]
            untraced = check_numbers(run["answer"], run["calls"])
            out["untraced"] = " ".join(str(n) for n in untraced)

            # TOOL CHOICE
            if row["expected_tool"] == "none":
                out["tool"] = not called
            else:
                out["tool"] = row["expected_tool"] in called
            # ARGUMENTS (only scored if the right tool was called)
            if out["tool"] and row["expected_tool"] != "none":
                out["args"] = any(same_args(c["args"], expected_args)
                                  for c in run["calls"] if c["name"] == row["expected_tool"])
            # ANSWER: expected figure appears, and no untraced numbers
            if row["expected_value"]:
                out["answer"] = round(float(row["expected_value"]), 2) in numbers_in(run["answer"]) and not untraced

        for stage, key in [("TOOL CHOICE", "tool"), ("ARGUMENTS", "args"),
                           ("CALCULATION", "calc"), ("ANSWER", "answer")]:
            if out[key] is False:
                out["first_fail"] = stage
                break
        results.append(out)
        print(f"{out['id']}  tool {mark(out['tool']):4}  args {mark(out['args']):4}  calc {mark(out['calc']):4}  "
              f"answer {mark(out['answer']):4}  first fail: {out['first_fail']:11}  called: {out['called']}"
              + (f"  untraced: {out['untraced']}" if out["untraced"] else ""))

    print("\nStage scores (OK / scored):")
    for stage, key in [("TOOL CHOICE", "tool"), ("ARGUMENTS", "args"), ("CALCULATION", "calc"), ("ANSWER", "answer")]:
        scored = [r[key] for r in results if r[key] is not None]
        if scored:
            print(f"  {stage:12} {sum(scored)}/{len(scored)} = {sum(scored) / len(scored):.0%}")

    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows({k: mark(v) if k in ("tool", "args", "calc", "answer") else v for k, v in r.items()}
                         for r in results)
    print(f"\nSaved {RESULTS.relative_to(HERE)}")


if __name__ == "__main__":
    main()