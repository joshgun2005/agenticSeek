# Execution Report — Parts 2 & 3

This document details **how Part 2 (Region Integration & KPI Enrichment)** and
**Part 3 (Marketing Spend & ROI Analysis)** were executed. Both stages consume the
clean dataset produced in **Part 1** (`deliverables/data/sales_orders_clean.csv`,
198,903 rows) and the two reference files.

---

## Part 2 — Region Integration & KPI Enrichment

### Objective
Attach demographic context (population) to each sale and compute per-region and
per-capita performance KPIs, so that regions of very different sizes can be
compared fairly.

### Inputs
| File | Role | Key columns |
|------|------|-------------|
| `sales_orders_clean.csv` | Fact table (one row = one order) | `region`, `revenue`, `gross_margin_profit`, `discount`, `quantity`, `price` |
| `regions_reference.csv` | Dimension table | `region`, `population_mln` |

### Method
1. **Join.** Left-join the clean sales to the region reference on the `region`
   key. The assert below guarantees every sale maps to a known region
   (no unmatched values after Part 1 dropped the 260 blank regions):
   ```python
   sales = df.merge(regions, on="region", how="left")
   assert sales["population_mln"].isna().sum() == 0   # 0 unmatched regions
   ```
2. **Aggregate.** Group by `region` and compute order count, total revenue,
   total gross profit, average discount and average price.
3. **Derive KPIs.**
   ```python
   region_stats["aov"]               = region_stats["revenue"] / region_stats["orders"]
   region_stats["revenue_per_capita"] = region_stats["revenue"] / (region_stats["population_mln"] * 1_000_000)
   ```
4. **Category × region** pivot (`pivot_table` on `revenue`) and **channel mix**
   (`value_counts` on `channel`) give the secondary breakdowns used in the report.

### Results — per-region KPI table
| Region | Orders | Revenue | Profit | AOV | Avg disc. | Pop. (M) | Rev/capita |
|--------|-------:|--------:|-------:|----:|----------:|---------:|-----------:|
| Moscow | 59,471 | ₽535.5M | ₽112.1M | ₽9,004 | 8.8% | 13.0 | ₽41 |
| Saint Petersburg | 35,590 | ₽317.7M | ₽66.7M | ₽8,926 | 8.9% | 5.6 | ₽57 |
| Yekaterinburg | 24,043 | ₽213.3M | ₽44.8M | ₽8,873 | 8.9% | 1.5 | ₽142 |
| Krasnodar | 19,839 | ₽179.3M | ₽37.4M | ₽9,040 | 8.9% | 1.3 | ₽138 |
| Novosibirsk | 20,079 | ₽177.8M | ₽37.1M | ₽8,856 | 8.9% | 1.6 | ₽111 |
| Kazan | 16,243 | ₽144.6M | ₽30.2M | ₽8,902 | 8.9% | 1.3 | ₽111 |
| Nizhny Novgorod | 13,786 | ₽123.3M | ₽25.7M | ₽8,943 | 8.9% | 1.3 | ₽95 |
| Samara | 9,852 | ₽88.1M | ₽18.3M | ₽8,938 | 8.9% | 1.1 | ₽80 |

### Findings
- **Absolute leader:** Moscow — ₽535.5M revenue from
  59,471 orders (AOV ₽9,004).
- **Per-capita leader:** Yekaterinburg — ₽142 per
  resident, because its population is far smaller than Moscow's while spend stays
  high. This is the key insight a raw revenue ranking would hide.
- **Profitability** tracks revenue closely; blended gross margin is roughly
  20.9% across all regions, i.e. no
  region is structurally less profitable.
- **Channel mix** is dominated by *Online* (103,787
  orders), followed by *Retail* and *Partners* — useful for allocating
  region-level marketing effort.

---

## Part 3 — Marketing Spend & ROI Analysis

### Objective
Quantify how effectively marketing budget translates into sales, and find the
months / campaigns that deliver the best return.

### Inputs
| File | Role | Grain |
|------|------|-------|
| `sales_orders_clean.csv` | Revenue & order facts | order-level |
| `marketing_spend.csv` | Spend & campaign counts | one row per `month` |

### Method
1. **Monthly roll-up** of the clean sales:
   ```python
   monthly = (df.groupby("month")
                .agg(orders=("revenue","size"),
                     revenue=("revenue","sum"),
                     profit=("gross_margin_profit","sum"))
                .reset_index())
   ```
2. **Join** to marketing on the `month` key (both sides truncated to
   `YYYY-MM`):
   ```python
   mkt_monthly = monthly.merge(mkt, on="month", how="left")
   ```
3. **ROI metrics** per month:
   ```python
   mkt_monthly["roas"]            = mkt_monthly["revenue"] / mkt_monthly["marketing_spend"]
   mkt_monthly["cac"]             = mkt_monthly["marketing_spend"] / mkt_monthly["orders"]
   mkt_monthly["rev_per_campaign"]= mkt_monthly["revenue"] / mkt_monthly["number_of_campaigns"]
   ```
4. **Correlation** between spend and revenue:
   `corr = mkt_monthly["marketing_spend"].corr(mkt_monthly["revenue"])`.

### Results — monthly marketing performance
| Month | Orders | Revenue | Spend | Campaigns | ROAS | CAC | Rev/camp. |
|-------|-------:|--------:|------:|----------:|-----:|----:|----------:|
| 2024-11 | 7,258 | ₽76.6M | ₽3.4M | 4 | 22.8x | ₽463 | ₽19.1M |
| 2024-12 | 7,667 | ₽80.3M | ₽3.4M | 5 | 23.6x | ₽444 | ₽16.1M |
| 2025-01 | 7,877 | ₽69.0M | ₽2.2M | 7 | 32.0x | ₽274 | ₽9.9M |
| 2025-02 | 6,971 | ₽60.3M | ₽2.2M | 7 | 27.6x | ₽314 | ₽8.6M |
| 2025-03 | 7,969 | ₽69.6M | ₽2.2M | 6 | 31.5x | ₽278 | ₽11.6M |
| 2025-04 | 7,765 | ₽67.2M | ₽2.2M | 6 | 30.0x | ₽289 | ₽11.2M |
| 2025-05 | 7,997 | ₽68.5M | ₽2.3M | 4 | 30.1x | ₽284 | ₽17.1M |
| 2025-06 | 7,978 | ₽69.8M | ₽2.3M | 5 | 30.3x | ₽288 | ₽14.0M |
| 2025-07 | 8,110 | ₽69.7M | ₽2.3M | 4 | 29.9x | ₽287 | ₽17.4M |
| 2025-08 | 8,381 | ₽71.8M | ₽2.4M | 3 | 30.5x | ₽281 | ₽23.9M |
| 2025-09 | 8,308 | ₽73.1M | ₽2.4M | 8 | 30.6x | ₽287 | ₽9.1M |
| 2025-10 | 8,502 | ₽73.0M | ₽2.4M | 7 | 30.2x | ₽284 | ₽10.4M |
| 2025-11 | 8,332 | ₽88.9M | ₽3.9M | 4 | 22.7x | ₽470 | ₽22.2M |
| 2025-12 | 8,915 | ₽94.2M | ₽4.0M | 3 | 23.8x | ₽444 | ₽31.4M |
| 2026-01 | 8,786 | ₽77.3M | ₽2.5M | 4 | 30.9x | ₽285 | ₽19.3M |
| 2026-02 | 8,147 | ₽70.4M | ₽2.5M | 4 | 27.8x | ₽311 | ₽17.6M |
| 2026-03 | 9,028 | ₽78.9M | ₽2.6M | 3 | 30.8x | ₽283 | ₽26.3M |
| 2026-04 | 8,284 | ₽69.7M | ₽2.4M | 4 | 29.0x | ₽290 | ₽17.4M |
| 2026-05 | 8,642 | ₽72.9M | ₽3.6M | 3 | 20.0x | ₽422 | ₽24.3M |
| 2026-06 | 8,440 | ₽71.9M | ₽2.5M | 4 | 29.2x | ₽291 | ₽18.0M |
| 2026-07 | 8,815 | ₽75.8M | ₽2.5M | 4 | 30.5x | ₽282 | ₽19.0M |
| 2026-08 | 8,945 | ₽76.9M | ₽2.5M | 3 | 30.6x | ₽281 | ₽25.6M |
| 2026-09 | 8,615 | ₽75.5M | ₽2.5M | 4 | 29.7x | ₽295 | ₽18.9M |
| 2026-10 | 9,171 | ₽78.2M | ₽2.6M | 8 | 30.5x | ₽280 | ₽9.8M |

### Findings
- **Spend ↔ revenue correlation:** **r = 0.79** — a strong
  positive relationship; higher monthly budgets generally buy higher revenue.
- **Blended ROAS for the period:** **27.9x** on total spend of
  ₽63.7M versus ₽1,779.6M revenue. Every ₽1 of marketing
  returned ~₽28.
- **Best month:** **2025-01** at **32.0x** ROAS
  (spend ₽2.2M, revenue ₽69.0M).
- **Worst month:** **2026-05** at **20.0x** ROAS — the two
  holiday-peak months (Nov/Dec) show the **lowest** efficiency because spend was
  raised sharply (≈₽3.9M) for the campaigns while incremental revenue did not
  scale proportionally. This is a clear optimisation signal: cap holiday spend or
  shift it earlier.
- **Cost per order (CAC)** stays in a tight ₽₽274–₽₽470
  band; the peaks again coincide with the high-spend holiday months.
- **Revenue per campaign** is highest when few, large campaigns run (e.g.
  months with 3 campaigns), suggesting consolidation beats spreading budget thin.

---

## Reproducibility
```
python3 scripts/clean_pipeline.py        # Part 1 -> clean CSV + audit JSON
python3 scripts/analyze_and_report.py    # Parts 2 & 3 -> charts + analysis objects
python3 scripts/build_deliverables.py    # -> report.html + this file
```
All numbers above are produced directly from the data by these scripts; no value
was entered by hand.
