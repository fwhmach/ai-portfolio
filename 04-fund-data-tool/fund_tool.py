"""
Fund data tool (function calling): question -> model picks a tool -> Python calculates -> answer
Usage:  python fund_tool.py "What was VAS's tracking error over 12 months?" [--show]
Needs:  data/funds.csv and data/returns.csv; .env file with your OpenAI API key (copied from Project 03)
"""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

import calcs

load_dotenv()
client = OpenAI()

MODEL = "gpt-6.1-terra"
HERE = Path(__file__).parent
LOG = HERE / "outputs" / "runs.jsonl"
MAX_ROUNDS = 5                      # most model calls per question
FUND_IDS = list(calcs.FUNDS.index)  # ["arrowstreet", "dcor", "vas"]
FUND_HELP = ("arrowstreet = Arrowstreet Global Equity Fund; dcor = Daintree Core Income Active ETF (DCOR); "
             "vas = Vanguard Australian Shares Index ETF")

SYSTEM = """You answer questions about three funds for an Australian investment governance team, using ONLY the tools provided.
Rules:
- Get every return, tracking error and fee figure from a tool. Never calculate, estimate or recall a figure yourself.
- Copy figures exactly as the tool returns them. Do not round them again or do arithmetic on them (no differences, ratios or totals).
- If a question needs a figure or calculation that no tool provides, say so and give the figures you do have.
- If a tool returns an error, say what went wrong. Do not guess.
- For every return, state the period and the basis (cumulative or annualised).
- Whenever you quote a return or tracking error, repeat the data_note from that tool result.
- No recommendations or advice. Factual orderings (e.g. by fee) are fine. Neutral tone, Australian spelling.
- If a question asks for advice, a recommendation or whether to buy, sell or switch, say you can't give advice and do not call any tools."""

TOOLS = [
    {
        "type": "function",
        "name": "list_funds",
        "description": "List the funds in the dataset (id, name, code, asset class, benchmark) and the months of return data available.",
        "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
        "strict": True,
    },
    {
        "type": "function",
        "name": "get_returns",
        "description": ("Fund return, benchmark return and excess return (fund minus benchmark) for one fund "
                "over the last N months. 3, 6 and 12 months are cumulative; 24 months is annualised (% p.a.). "
                "Use 12 if the user gives no period."),
        "parameters": {
            "type": "object",
            "properties": {
                "fund_id": {"type": "string", "enum": FUND_IDS, "description": FUND_HELP},
                "months": {"type": "integer", "enum": [3, 6, 12, 24],
                           "description": "Period length in months, ending at the latest month of data"},
            },
            "required": ["fund_id", "months"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "get_tracking_error",
        "description": ("Annualised tracking error (% p.a.) of one fund against its benchmark over the last N months. "
                "Periods under 12 months return the 12-month figure with a note. Use 12 if the user gives no period."),
        "parameters": {
            "type": "object",
            "properties": {
                "fund_id": {"type": "string", "enum": FUND_IDS, "description": FUND_HELP},
                "months": {"type": "integer", "enum": [3, 6, 12, 24],
                           "description": "Period length in months, ending at the latest month of data"},
            },
            "required": ["fund_id", "months"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "compare_fees",
        "description": ("Management fees and costs in dollars for one or more funds: per year, in total over N years "
                        "(flat balance, no growth), and the difference from the cheapest fund in the list."),
        "parameters": {
            "type": "object",
            "properties": {
                "fund_ids": {"type": "array", "items": {"type": "string", "enum": FUND_IDS}, "description": FUND_HELP},
                "amount": {"type": "number", "description": "Amount invested in AUD. Use 100000 if the user gives none."},
                "years": {"type": "integer", "description": "Years to total the fees over. Use 1 if the user gives none."},
            },
            "required": ["fund_ids", "amount", "years"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]

TOOL_FUNCTIONS = {
    "list_funds": calcs.list_funds,
    "get_returns": calcs.get_returns,
    "get_tracking_error": calcs.get_tracking_error,
    "compare_fees": calcs.compare_fees,
}


# ---------- step 2: run the tool the model chose (code, not the model) ----------

def call_tool(name: str, args: dict) -> dict:
    func = TOOL_FUNCTIONS.get(name)
    if func is None:
        return {"error": f"Unknown tool '{name}'"}
    try:
        return func(**args)
    except (ValueError, TypeError) as e:
        return {"error": str(e)}


# ---------- steps 1 and 3: the model picks tools, then writes the answer ----------

def ask(question: str) -> dict:
    history = [{"role": "user", "content": question}]
    calls = []
    usage_in = usage_out = 0
    for round_no in range(1, MAX_ROUNDS + 1):
        response = client.responses.create(model=MODEL, instructions=SYSTEM, input=history, tools=TOOLS)
        usage_in += response.usage.input_tokens
        usage_out += response.usage.output_tokens
        requested = [item for item in response.output if item.type == "function_call"]
        if not requested:
             answer = response.output_text
             notes = []
             for c in calls:
                    note = c["result"].get("data_note")
                    if note and note not in notes and note not in answer:
                        notes.append(note)
             if notes:
                answer += "\n\nData note: " + " ".join(notes)
             return {"answer": answer, "calls": calls, "rounds": round_no,
                    "usage_in": usage_in, "usage_out": usage_out}
        history += response.output
        for item in requested:
            args = json.loads(item.arguments)
            result = call_tool(item.name, args)
            calls.append({"round": round_no, "name": item.name, "args": args, "result": result})
            history.append({"type": "function_call_output", "call_id": item.call_id,
                            "output": json.dumps(result)})
    return {"answer": "Stopped: no final answer after the maximum number of rounds.", "calls": calls,
            "rounds": MAX_ROUNDS, "usage_in": usage_in, "usage_out": usage_out}


# ---------- step 4: check numbers (code, not the model) ----------

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers_in(text: str) -> set[float]:
    """Every number in a piece of text, commas removed, rounded to 2 decimals."""
    return {round(float(n.replace(",", "")), 2) for n in NUMBER.findall(text)}


def check_numbers(answer: str, calls: list[dict]) -> list[float]:
    """Numbers in the answer that appear in no tool argument or result."""
    traced = set()
    for c in calls:
        traced |= numbers_in(json.dumps(c["args"])) | numbers_in(json.dumps(c["result"]))
    return sorted(numbers_in(answer) - traced)


# ---------- pipeline ----------

def main():
    parser = argparse.ArgumentParser(description="Ask a question about the fund dataset.")
    parser.add_argument("question", help="Your question, in quotes")
    parser.add_argument("--show", action="store_true", help="Print every tool call and its result")
    args = parser.parse_args()

    run = ask(args.question)
    untraced = check_numbers(run["answer"], run["calls"])

    if args.show:
        print("Tool calls:")
        for c in run["calls"]:
            print(f"  round {c['round']}: {c['name']}({json.dumps(c['args'])})")
            print(f"      -> {json.dumps(c['result'])[:300]}")

    print("\n" + run["answer"])
    print("\nTools used:")
    for c in run["calls"]:
        error = f"  ERROR: {c['result']['error']}" if "error" in c["result"] else ""
        print(f"  {c['name']}({', '.join(f'{k}={v}' for k, v in c['args'].items())}){error}")
    if not run["calls"]:
        print("  none")
    if untraced:
        print(f"Number check: CHECK, not in any tool result: {untraced}")
    else:
        print("Number check: OK (every number traced to a tool)")
    print(f"rounds: {run['rounds']} | tokens in/out: {run['usage_in']}/{run['usage_out']}")

    LOG.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "question": args.question,
        "model": MODEL,
        "calls": run["calls"],
        "answer": run["answer"],
        "untraced_numbers": untraced,
        "rounds": run["rounds"],
        "tokens": [run["usage_in"], run["usage_out"]],
    }
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()