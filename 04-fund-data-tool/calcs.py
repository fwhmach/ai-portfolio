"""
Fund calculations: pure Python and pandas, no API calls.
Every figure the model reports comes from these functions.
"""
import math
from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent / "data"
REAL_NOTE = "Fund returns are calculated from public unit prices and distributions. Not financial advice."
ILLUSTRATIVE_NOTE = ("Benchmark returns in this period include ILLUSTRATIVE (made-up) figures, so the benchmark, "
                     "excess return and tracking error are illustrative only. Not financial advice.")

FUNDS = pd.read_csv(DATA / "funds.csv", index_col="fund_id")
RETURNS = pd.read_csv(DATA / "returns.csv", comment="#", parse_dates=["month"])
RETURNS = RETURNS.sort_values(["fund_id", "month"])


# ---------- helpers ----------

def window(fund_id: str, months: int) -> pd.DataFrame:
    """The last `months` rows of returns for one fund."""
    if fund_id not in FUNDS.index:
        raise ValueError(f"Unknown fund_id '{fund_id}'. Known: {', '.join(FUNDS.index)}")
    rows = RETURNS[RETURNS["fund_id"] == fund_id].tail(months)
    if len(rows) < months:
        raise ValueError(f"Only {len(rows)} months of data for {fund_id}, asked for {months}")
    return rows


def cumulative(pcts: pd.Series) -> float:
    """Compound monthly % returns into one period % return."""
    return ((1 + pcts / 100).prod() - 1) * 100


def annualise(cum_pct: float, months: int) -> float:
    """Convert a cumulative % return over `months` into % per year."""
    return ((1 + cum_pct / 100) ** (12 / months) - 1) * 100


def period(rows: pd.DataFrame) -> str:
    return f"{rows['month'].iloc[0]:%b %Y} to {rows['month'].iloc[-1]:%b %Y}"


def data_note(rows: pd.DataFrame) -> str:
    """The disclosure for these rows: illustrative if any row's source says so."""
    if rows["source"].str.contains("ILLUSTRATIVE").any():
        return ILLUSTRATIVE_NOTE
    return REAL_NOTE


def r2(x: float) -> float:
    """Round to 2 decimals; + 0.0 turns -0.0 into 0.0."""
    return round(x, 2) + 0.0


# ---------- tool 1: list funds ----------

def list_funds() -> dict:
    funds = FUNDS.reset_index()[["fund_id", "fund_name", "code", "asset_class", "benchmark"]]
    return {"funds": funds.to_dict(orient="records"),
            "returns_available": period(RETURNS.drop_duplicates("month")),
            "data_note": ("Fund returns for all three funds are calculated from public unit prices and distributions. "
                "Benchmarks are ILLUSTRATIVE (made up) for VAS from Apr 2025 and for Arrowstreet in all months; "
                "the DCOR benchmark is real. Fees are from each fund's PDS. Not financial advice.")}


# ---------- tool 2: returns ----------

def get_returns(fund_id: str, months: int) -> dict:
    rows = window(fund_id, months)
    fund = cumulative(rows["fund_return_pct"])
    bmk = cumulative(rows["benchmark_return_pct"])
    basis = "cumulative"
    if months > 12:
        fund, bmk = annualise(fund, months), annualise(bmk, months)
        basis = "annualised (% p.a.)"
    return {
        "fund_id": fund_id,
        "fund_name": FUNDS.loc[fund_id, "fund_name"],
        "benchmark": FUNDS.loc[fund_id, "benchmark"],
        "period": period(rows),
        "months": months,
        "basis": basis,
        "fund_return_pct": r2(fund),
        "benchmark_return_pct": r2(bmk),
        "excess_return_pct": r2(fund - bmk),
        "data_note": data_note(rows),
    }


# ---------- tool 3: tracking error ----------

def get_tracking_error(fund_id: str, months: int) -> dict:
    if months < 12:
        result = get_tracking_error(fund_id, 12)
        result["note"] = f"{months}-month tracking error isn't available (needs at least 12 months); this is the 12-month figure."
        return result
    rows = window(fund_id, months)
    active = rows["fund_return_pct"] - rows["benchmark_return_pct"]
    te = active.std(ddof=1) * math.sqrt(12)
    return {
        "fund_id": fund_id,
        "fund_name": FUNDS.loc[fund_id, "fund_name"],
        "benchmark": FUNDS.loc[fund_id, "benchmark"],
        "period": period(rows),
        "months": months,
        "tracking_error_pct_pa": r2(te),
        "method": "standard deviation of monthly (fund - benchmark) returns, sample (n-1), x sqrt(12)",
        "data_note": data_note(rows),
    }


# ---------- tool 4: fee comparison ----------

def compare_fees(fund_ids: list[str], amount: float, years: int) -> dict:
    unknown = [f for f in fund_ids if f not in FUNDS.index]
    if unknown:
        raise ValueError(f"Unknown fund_id(s): {', '.join(unknown)}")
    if amount <= 0 or years <= 0:
        raise ValueError("amount and years must be positive")
    table = FUNDS.loc[fund_ids, ["fund_name", "mgmt_fee_pct", "fee_source"]].copy()
    table["annual_fee_aud"] = amount * table["mgmt_fee_pct"] / 100
    table["total_fee_aud"] = table["annual_fee_aud"] * years
    table["difference_vs_cheapest_aud"] = table["total_fee_aud"] - table["total_fee_aud"].min()
    table = table.sort_values("mgmt_fee_pct").round(2)
    return {
        "amount_aud": amount,
        "years": years,
        "funds": table.reset_index().to_dict(orient="records"),
        "basis": "management fees and costs only, flat balance (no growth), excludes buy/sell spreads and brokerage",
    }