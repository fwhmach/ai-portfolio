"""
Build Arrowstreet monthly returns (Dec 2024 to Nov 2026) into data/returns.csv.

Fund:      Arrowstreet Global Equity Fund (MAQ0464AU). Total return from unit prices + distributions, reinvested at the
           ex-distribution price. Prices: Macquarie NAV (4 dp) from 17 Jul 2025, Investing.com (3 dp) before.
           Reconciled to the Macquarie monthly report at 30 Nov 2026.
Benchmark: ILLUSTRATIVE (no MSCI data is used). Fund return minus a made-up monthly active return (fixed seed),
           shifted per block so the benchmark matches the report's 1-month, 3-month and 1-year benchmark returns.
Usage:     python build_arrowstreet_returns.py
Needs:     data/raw/Arrowstreet_Macquarie_Prices.csv, data/raw/Arrowstreet_Investing_Prices.csv,
           data/raw/Arrowstreet_Distributions.xlsx
"""
import numpy as np
import pandas as pd

from build_utils import RAW, compound, reconcile, save_rows, solve_shift

REPORT = "Macquarie monthly report 30 Nov 2026"
PUBLISHED_FUND = {1: 1.60, 3: 0.19, 12: 15.64}   # "Total Fund return (net)"
PUBLISHED_BMK = {1: 3.12, 3: 2.16, 12: 7.91}     # "Benchmark return"
SWITCH = pd.Timestamp("2025-07-17")              # first date in the Macquarie price file
ACTIVE_SD = 0.6                                  # made-up monthly active-return spread, % (about 2% p.a.)

# ---------- prices: Macquarie from 17 Jul 2025, Investing.com before ----------

mq = pd.read_csv(RAW / "Arrowstreet_Macquarie_Prices.csv").dropna(subset=["Valuation Date"])
mq = mq.set_index(pd.to_datetime(mq["Valuation Date"], format="%d %b %Y"))
inv = pd.read_csv(RAW / "Arrowstreet_Investing_Prices.csv")
inv = inv.set_index(pd.to_datetime(inv["Date"], format="%b %d, %Y"))["Price"].astype(float)
price = pd.concat([inv[inv.index < SWITCH], mq["NAV price"].astype(float)[mq.index >= SWITCH]]).sort_index()

# ---------- distributions ----------

dist = pd.read_excel(RAW / "Arrowstreet_Distributions.xlsx", header=2).dropna(subset=["Ex Distribution Date"])
dist["ex"] = pd.to_datetime(dist["Ex Distribution Date"])
dist["amount"] = dist["Distribution Amount (DPU)"].astype(float)   # rounded to 2 dp in this file
for day, cpu in mq["CPU"].dropna().items():                         # exact cents per unit from Macquarie
    dist.loc[dist["ex"] == day, "amount"] = cpu / 100
dist = dist[(dist["ex"] >= "2024-11-30") & (dist["amount"] > 0)]

# The price on the distribution date is cum-distribution, so the new units start from the next price date
units = pd.Series(1.0, index=price.index)
for _, d in dist.iterrows():
    cum = price[:d["ex"]].iloc[-1]                                   # last price on or before that date
    units[units.index > d["ex"]] *= 1 + d["amount"] / (cum - d["amount"])
tr = (price * units).resample("ME").last()["2024-11":"2026-11"]
fund = tr.pct_change().dropna() * 100

# ---------- benchmark: ILLUSTRATIVE, calibrated to the report ----------

active = pd.Series(np.random.default_rng(2026).normal(0, ACTIVE_SD, len(fund)), index=fund.index)
made_up = fund - active
solved = pd.Series(dtype=float)
for start, end, n in [("2026-11", "2026-11", 1), ("2026-09", "2026-10", 3), ("2025-12", "2026-08", 12)]:
    needed = (1 + PUBLISHED_BMK[n] / 100) / (1 + compound(solved) / 100) * 100 - 100
    solved = pd.concat([made_up[start:end] + solve_shift(made_up[start:end], needed), solved])
bmk = pd.concat([made_up["2024-12":"2025-11"], solved]).sort_index()

# ---------- save ----------

arr = pd.DataFrame({
    "month": fund.index.strftime("%Y-%m"),
    "fund_id": "arrowstreet",
    "fund_return_pct": fund.round(4).values,
    "benchmark_return_pct": bmk.reindex(fund.index).round(4).values,
    "source": [f"Fund: {'Macquarie NAV' if m >= SWITCH else 'Investing.com price'} + distributions (public), "
               f"reconciled to {REPORT} | Benchmark: ILLUSTRATIVE, calibrated to {REPORT} (no MSCI data)"
               for m in fund.index],
})
save_rows(arr, ["arrowstreet"])

reconcile("Arrowstreet fund vs report", {n: compound(arr["fund_return_pct"].tail(n)) for n in PUBLISHED_FUND},
          PUBLISHED_FUND)
reconcile("Arrowstreet benchmark vs report", {n: compound(arr["benchmark_return_pct"].tail(n)) for n in PUBLISHED_BMK},
          PUBLISHED_BMK)