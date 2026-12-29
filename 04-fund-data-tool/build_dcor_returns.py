"""
Build DCOR monthly returns (Dec 2024 to Nov 2026) into data/returns.csv.

Fund:      Daintree Core Income Active ETF (ASX: DCOR). Total return from daily NAV + monthly distributions,
           reinvested at the ex-date NAV (public Daintree data). Reconciled to the DCOR factsheet at 30 Nov 2026.
Benchmark: RBA Cash Rate Total Return Index (RBA Statistical Table F1, public), month-end to month-end.
Usage:     python build_dcor_returns.py
Needs:     data/raw/DCOR_NAV_History.xlsx, data/raw/DCOR_Distributions.xlsx, data/raw/RBA_f01d.xlsx
"""
import pandas as pd

from build_utils import RAW, compound, reconcile, save_rows

FACTSHEET = "DCOR factsheet 30 Nov 2026"
PUBLISHED_FUND = {1: 0.35, 3: 1.10, 12: 5.08}   # "Daintree Core Income Active ETF" row (net of fees)
PUBLISHED_CASH = {1: 0.40, 3: 1.15, 12: 4.19}   # "RBA Cash Rate" row

# ---------- fund: NAV + distributions ----------

cells = pd.read_excel(RAW / "DCOR_NAV_History.xlsx", header=None)[0].tolist()[2:]   # date, price, date, price...
nav = pd.Series(cells[1::2], index=pd.to_datetime(cells[0::2])).astype(float).sort_index()

dist = pd.read_excel(RAW / "DCOR_Distributions.xlsx")
dist["ex"] = pd.to_datetime(dist["Ex-Date"])
dist["amount"] = dist["Amount ($/Unit)"].astype(float)
missing = [d.date() for d in dist["ex"] if d not in nav.index]
if missing:
    raise ValueError(f"Ex-dates with no NAV: {missing}")

units = pd.Series(1.0, index=nav.index)
for _, d in dist.iterrows():
    units[units.index >= d["ex"]] *= 1 + d["amount"] / nav[d["ex"]]   # reinvest at the ex-date NAV
tr = (nav * units).resample("ME").last()["2024-11":"2026-11"]
fund = tr.pct_change().dropna() * 100

# ---------- benchmark: RBA Cash Rate Total Return Index ----------

f1 = pd.read_excel(RAW / "RBA_f01d.xlsx", header=None)
col = f1.iloc[1].tolist().index("Total Return Index")          # find the column by its title (row 2)
cash = f1.iloc[11:, [0, col]].dropna()                           # data starts on row 12
cash = cash.set_index(pd.to_datetime(cash[0]))[col].astype(float)
bmk = cash.resample("ME").last()["2024-11":"2026-11"].pct_change().dropna() * 100

# ---------- save ----------

dcor = pd.DataFrame({
    "month": fund.index.strftime("%Y-%m"),
    "fund_id": "dcor",
    "fund_return_pct": fund.round(4).values,
    "benchmark_return_pct": bmk.reindex(fund.index).round(4).values,
    "source": (f"Fund: Daintree DCOR NAV + distributions (public), reconciled to {FACTSHEET} | "
               "Benchmark: RBA Cash Rate Total Return Index (RBA Table F1, public)"),
})
save_rows(dcor, ["dcor"])

reconcile("DCOR fund vs factsheet", {n: compound(dcor["fund_return_pct"].tail(n)) for n in PUBLISHED_FUND},
          PUBLISHED_FUND)
reconcile("RBA cash vs factsheet", {n: compound(dcor["benchmark_return_pct"].tail(n)) for n in PUBLISHED_CASH},
          PUBLISHED_CASH)