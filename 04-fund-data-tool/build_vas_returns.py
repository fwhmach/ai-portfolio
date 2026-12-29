"""
Build VAS monthly returns (Dec 2024 to Nov 2026) into data/returns.csv.

Fund:      total return from daily NAV + quarterly distributions, reinvested at Vanguard's re-invest price on the
           ex-date (public Vanguard data). Reconciled to the VAS factsheet at 30 Nov 2026.
Benchmark: S&P/ASX 300 Accumulation (total return) month-ends for Dec 2024 to Mar 2025 (Investing.com; the series
           stops on 1 Apr 2025). Apr 2025 to Nov 2026 is ILLUSTRATIVE: fund return + a constant per block, set so the
           benchmark matches the factsheet's published 1, 3, 6 and 12-month benchmark returns.
Usage:     python build_vas_returns.py
Needs:     data/raw/VAS_Prices_History_19_12_2026.xlsx, data/raw/VAS_Distribution_History_19_12_2026.xlsx,
           data/raw/SP_ASX_300_Accumulated_Historical_Data.csv   (data/raw/ is never committed)
"""
import pandas as pd

from build_utils import RAW, compound, money, reconcile, save_rows, solve_shift

FACTSHEET = "VAS factsheet 30 Nov 2026"
PUBLISHED_FUND = {1: 0.49, 3: -0.86, 6: 3.45, 12: 6.36}   # "ETF total" column (net of fees)
PUBLISHED_BMK = {1: 0.49, 3: -0.86, 6: 3.50, 12: 6.40}    # "Bmk" column (S&P/ASX 300, total return)

# ---------- fund: total return from NAV + distributions ----------

nav = pd.read_excel(RAW / "VAS_Prices_History_19_12_2026.xlsx")
nav = nav.set_index(pd.to_datetime(nav["Date"], format="%d %b %Y"))["NAV"].pipe(money).sort_index()

dist = pd.read_excel(RAW / "VAS_Distribution_History_19_12_2026.xlsx")
dist["ex"] = pd.to_datetime(dist["Ex-entitlement date"], format="%d %b %Y")
dist["reinvest"] = money(dist["Re-invest price"])

units = pd.Series(1.0, index=nav.index)
for _, d in dist.iterrows():
    units[units.index >= d["ex"]] *= 1 + (d["CPU"] / 100) / d["reinvest"]   # cents -> $; buy units at re-invest price
tr = (nav * units).resample("ME").last()["2024-11":"2026-11"]
fund = tr.pct_change().dropna() * 100

# ---------- benchmark: real Dec 2024 to Mar 2025 ----------

acc = pd.read_csv(RAW / "SP_ASX_300_Accumulated_Historical_Data.csv")
acc = acc.set_index(pd.to_datetime(acc["Date"], format="%d/%m/%Y"))["Price"].pipe(money).sort_index()
bmk_real = acc.resample("ME").last()["2024-11":"2025-03"].pct_change().dropna() * 100

# ---------- benchmark: ILLUSTRATIVE Apr 2025 to Nov 2026 ----------

early = fund["2025-04":"2025-11"] + 0.07 / 12          # no published target: fund + monthly fee (0.07% / 12)
solved = pd.Series(dtype=float)
for start, end, n in [("2026-11", "2026-11", 1), ("2026-09", "2026-10", 3),
                      ("2026-06", "2026-08", 6), ("2025-12", "2026-05", 12)]:
    needed = (1 + PUBLISHED_BMK[n] / 100) / (1 + compound(solved) / 100) * 100 - 100
    solved = pd.concat([fund[start:end] + solve_shift(fund[start:end], needed), solved])
bmk = pd.concat([bmk_real, early, solved]).sort_index()

# ---------- save ----------

fund_src = f"Fund: Vanguard NAV + distributions (public), reconciled to {FACTSHEET}"
bmk_src = {m: ("Benchmark: S&P/ASX 300 Accumulation month-ends (Investing.com)" if m in bmk_real.index
               else f"Benchmark: ILLUSTRATIVE, calibrated to {FACTSHEET}") for m in fund.index}
vas = pd.DataFrame({
    "month": fund.index.strftime("%Y-%m"),
    "fund_id": "vas",
    "fund_return_pct": fund.round(4).values,
    "benchmark_return_pct": bmk.reindex(fund.index).round(4).values,
    "source": [f"{fund_src} | {bmk_src[m]}" for m in fund.index],
})
save_rows(vas, ["vas"])

# ---------- reconcile from the saved (rounded) figures ----------

reconcile("VAS fund vs factsheet", {n: compound(vas["fund_return_pct"].tail(n)) for n in PUBLISHED_FUND}, PUBLISHED_FUND)
reconcile("VAS benchmark vs factsheet", {n: compound(vas["benchmark_return_pct"].tail(n)) for n in PUBLISHED_BMK},
          PUBLISHED_BMK)