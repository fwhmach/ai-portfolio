"""
Shared helpers for the build_*_returns.py scripts (no API calls).
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
RAW = HERE / "data" / "raw"
OUT = HERE / "data" / "returns.csv"
COLUMNS = ["month", "fund_id", "fund_return_pct", "benchmark_return_pct", "source"]
HEADER = ("# Mixed data: see the source column for each row. Rows marked ILLUSTRATIVE are made up for learning, "
          "NOT actual performance. Not financial advice.\n")


def money(col: pd.Series) -> pd.Series:
    """'$109.05' or '1,234.5' -> 109.05 / 1234.5"""
    return col.astype(str).str.replace("$", "", regex=False).str.replace(",", "", regex=False).astype(float)


def compound(pcts) -> float:
    """Compound a list of monthly % returns into one period % return."""
    total = 1.0
    for p in pcts:
        total *= 1 + p / 100
    return (total - 1) * 100


def solve_shift(months: pd.Series, target_pct: float) -> float:
    """The constant c that makes compound(months + c) equal target_pct (bisection)."""
    lo, hi = -5.0, 5.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if compound(months + mid) < target_pct:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def save_rows(new: pd.DataFrame, fund_ids: list[str]) -> None:
    """Replace these funds' rows in data/returns.csv (creating the file if needed); keep every other fund."""
    if OUT.exists():
        old = pd.read_csv(OUT, comment="#")
        out = pd.concat([old[~old["fund_id"].isin(fund_ids)], new], ignore_index=True)
    else:
        out = new
    out = out[COLUMNS].sort_values(["fund_id", "month"])
    with OUT.open("w", encoding="utf-8") as f:
        f.write(HEADER)
        out.to_csv(f, index=False)
    print(f"Wrote {len(new)} rows for {', '.join(fund_ids)} to data/returns.csv")


def reconcile(label: str, calc: dict, published: dict) -> None:
    """Print calculated vs published returns, and the gap."""
    print(f"\n{label}")
    print(f"{'months':>6} {'calc':>8} {'published':>10} {'gap':>6}")
    for n, pub in published.items():
        print(f"{n:>6} {calc[n]:8.2f} {pub:10.2f} {calc[n] - pub:6.2f}")