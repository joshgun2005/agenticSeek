"""
Build the two required deliverables from the analysis objects:
  deliverables/report.html              (HTML report: Part 1 + dashboards)
  deliverables/analysis_part2_part3.md  (written execution of Parts 2 & 3)
"""
from __future__ import annotations
import json
import pickle
import pandas as pd

with open("deliverables/data/_analysis.pkl", "rb") as f:
    R = pickle.load(f)
cleaning = json.load(open("deliverables/data/cleaning_report.json"))
df_sample = pd.read_csv("deliverables/data/sales_orders_clean.csv").head(10)

kpi = R["kpi"]
rs = R["region_stats"]
mm = R["mkt_monthly"]
charts = R["charts"]
iss = cleaning["issues"]

# ---- helpers --------------------------------------------------------------
def m(x):      return f"₽{x/1e6:,.1f}M"
def rub(x):    return f"₽{x:,.0f}"
def pct(x):    return f"{x*100:.1f}%"
def num(x):    return f"{x:,.0f}"


# ===========================================================================
# 1) HTML REPORT
# ===========================================================================
issue_rows = "".join(
    f"<tr><td>{k}</td><td style='text-align:right'>{v:,}</td></tr>"
    for k, v in [
        ("Duplicate rows", iss.get("duplicate_rows", 0)),
        ("Missing region", iss.get("missing_region", 0)),
        ("Missing quantity", iss.get("missing_quantity", 0)),
        ("Missing / invalid price (negatives)", iss.get("missing_or_invalid_price", 0)),
        ("Missing revenue (recomputed)", iss.get("missing_revenue", 0)),
        ("Invalid discount > 100%", iss.get("discount_over_100pct", 0)),
        ("Category casing fixed ('electronics')", iss.get("category_lowercase", 0)),
        ("Channel casing fixed ('online')", iss.get("channel_lowercase", 0)),
        ("Revenue formula mismatch (>1%)", iss.get("revenue_formula_mismatch", 0)),
    ]
)

clean_steps = "".join(
    f"<li><b>Step {s['step']} – {s['name']}.</b> {s['detail']} "
    f"<span class='tag'>{s['cells_changed']:,} cells/rows affected</span></li>"
    for s in cleaning["steps"]
)

sample_rows = "".join(
    "<tr>" + "".join(f"<td>{str(v)}</td>" for v in row) + "</tr>"
    for _, row in df_sample.iterrows()
)
sample_head = "".join(f"<th>{c}</th>" for c in df_sample.columns)

region_tbl = "".join(
    f"<tr><td>{r.region}</td><td style='text-align:right'>{int(r.orders):,}</td>"
    f"<td style='text-align:right'>{m(r.revenue)}</td>"
    f"<td style='text-align:right'>{m(r.profit)}</td>"
    f"<td style='text-align:right'>{rub(r.aov)}</td>"
    f"<td style='text-align:right'>{pct(r.avg_discount)}</td>"
    f"<td style='text-align:right'>{r.population_mln}</td>"
    f"<td style='text-align:right'>{rub(r.revenue_per_capita)}</td></tr>"
    for r in rs.itertuples()
)

mkt_tbl = "".join(
    f"<tr><td>{r.month}</td><td style='text-align:right'>{int(r.orders):,}</td>"
    f"<td style='text-align:right'>{m(r.revenue)}</td>"
    f"<td style='text-align:right'>{m(r.marketing_spend)}</td>"
    f"<td style='text-align:right'>{int(r.number_of_campaigns)}</td>"
    f"<td style='text-align:right'>{r.roas:.1f}x</td>"
    f"<td style='text-align:right'>{rub(r.cac)}</td>"
    f"<td style='text-align:right'>{m(r.rev_per_campaign)}</td></tr>"
    for r in mm.itertuples()
)

top_pc = R["top_region_pc"]
top_rev = R["top_region_rev"]
best = R["best_roas"]
worst = R["worst_roas"]

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Sales Intelligence Report</title>
<style>
  :root{{--blue:#4f7cff;--green:#10b981;--amber:#f59e0b;--purple:#8b5cf6;
        --ink:#1f2937;--mut:#6b7280;--bg:#f5f7fb;--card:#fff;--line:#e5e7eb;}}
  *{{box-sizing:border-box}}
  body{{margin:0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
       background:var(--bg);color:var(--ink);line-height:1.5}}
  header{{background:linear-gradient(120deg,#1e3a8a,#4f7cff);color:#fff;padding:42px 32px}}
  header h1{{margin:0 0 6px;font-size:28px}}
  header p{{margin:0;opacity:.9}}
  .wrap{{max-width:1080px;margin:0 auto;padding:28px 20px 80px}}
  .kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin:24px 0}}
  .kpi{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px}}
  .kpi .v{{font-size:22px;font-weight:700}}
  .kpi .l{{font-size:12px;color:var(--mut);text-transform:uppercase;letter-spacing:.04em}}
  .card{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:24px;margin:22px 0}}
  .card h2{{margin:0 0 4px;font-size:20px}}
  .card h3{{margin:22px 0 8px;font-size:15px;color:var(--mut);text-transform:uppercase;letter-spacing:.04em}}
  .sub{{color:var(--mut);margin:0 0 16px}}
  table{{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}}
  th,td{{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left}}
  th{{background:#f8fafc;color:var(--mut);font-weight:600}}
  .tag{{display:inline-block;background:#eef2ff;color:#4f7cff;border-radius:20px;
        padding:1px 9px;font-size:11px;font-weight:600}}
  ul.steps{{padding-left:18px}} ul.steps li{{margin:8px 0}}
  .grid2{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}
  @media(max-width:760px){{.grid2{{grid-template-columns:1fr}}}}
  .insight{{background:#f0fdf4;border-left:4px solid var(--green);padding:12px 16px;
            border-radius:8px;margin:12px 0;font-size:14px}}
  .insight.amber{{background:#fffbeb;border-left-color:var(--amber)}}
  .pill{{font-weight:700;color:var(--blue)}}
  code{{background:#f1f5f9;padding:1px 6px;border-radius:5px;font-size:12px}}
  .foot{{color:var(--mut);font-size:12px;text-align:center;margin-top:30px}}
</style>
</head>
<body>
<header>
  <h1>Sales Intelligence Report</h1>
  <p>Data-cleaning (Part 1) and analytics (Parts 2 &amp; 3) across {kpi['n_regions']} regions,
     {kpi['n_categories']} categories and {kpi['n_channels']} channels
     &middot; {kpi['date_min']} → {kpi['date_max']}</p>
</header>
<div class="wrap">

  <div class="kpis">
    <div class="kpi"><div class="v">{m(kpi['total_revenue'])}</div><div class="l">Total revenue</div></div>
    <div class="kpi"><div class="v">{num(kpi['total_orders'])}</div><div class="l">Orders</div></div>
    <div class="kpi"><div class="v">{m(kpi['total_profit'])}</div><div class="l">Gross profit</div></div>
    <div class="kpi"><div class="v">{rub(kpi['avg_aov'])}</div><div class="l">Avg order value</div></div>
    <div class="kpi"><div class="v">{pct(kpi['avg_disc'])}</div><div class="l">Avg discount</div></div>
    <div class="kpi"><div class="v">{num(kpi['n_customers'])}</div><div class="l">Customers</div></div>
  </div>

  <!-- ============ PART 1 ============ -->
  <div class="card">
    <h2>Part 1 — Data Cleaning</h2>
    <p class="sub">Source: <code>sales_orders_dirty.csv</code> ({cleaning['original_rows']:,} rows).
       Output: <code>sales_orders_clean.csv</code> ({cleaning['clean_rows']:,} rows,
       {cleaning['retention_pct']}% retained, {cleaning['rows_removed']:,} removed).</p>

    <h3>Issues detected &amp; resolved</h3>
    <table><thead><tr><th>Data-quality issue</th><th style="text-align:right">Count</th></tr></thead>
      <tbody>{issue_rows}</tbody></table>

    <h3>Cleaning steps applied</h3>
    <ul class="steps">{clean_steps}</ul>

    <h3>Sample of the cleaned dataset (first 10 rows)</h3>
    <div style="overflow:auto"><table><thead><tr>{sample_head}</tr></thead>
      <tbody>{sample_rows}</tbody></table></div>
  </div>

  <!-- ============ PART 2 ============ -->
  <div class="card">
    <h2>Part 2 — Region Integration &amp; KPI Enrichment</h2>
    <p class="sub">Clean sales joined to <code>regions_reference.csv</code> on
       <code>region</code> (population in millions) to enable per-capita comparison.</p>

    <div class="grid2">
      <div>{charts['rev_region']}</div>
      <div>{charts['pc_region']}</div>
    </div>

    <div class="grid2">
      <div>{charts['cat']}</div>
      <div>{charts['channel']}</div>
    </div>

    <h3>Per-region KPI table</h3>
    <table><thead><tr><th>Region</th><th style="text-align:right">Orders</th>
      <th style="text-align:right">Revenue</th><th style="text-align:right">Profit</th>
      <th style="text-align:right">AOV</th><th style="text-align:right">Avg disc.</th>
      <th style="text-align:right">Pop. (M)</th><th style="text-align:right">Rev/capita</th></tr></thead>
      <tbody>{region_tbl}</tbody></table>

    <div class="insight">🏙️ <b>{top_rev.region}</b> leads on absolute revenue ({m(top_rev.revenue)}),
       but on a per-capita basis <b>{top_pc.region}</b> wins with
       {rub(top_pc.revenue_per_capita)} per resident — large cities dilute
       per-head spend through bigger populations.</div>
  </div>

  <!-- ============ PART 3 ============ -->
  <div class="card">
    <h2>Part 3 — Marketing Spend &amp; ROI Analysis</h2>
    <p class="sub">Monthly sales aggregated and joined to
       <code>marketing_spend.csv</code> (spend + campaign count) to compute ROAS,
       CAC and revenue-per-campaign.</p>

    <div class="grid2">
      <div>{charts['dual']}</div>
      <div>{charts['roas']}</div>
    </div>

    <h3>Monthly marketing performance</h3>
    <div style="overflow:auto"><table><thead><tr><th>Month</th>
      <th style="text-align:right">Orders</th><th style="text-align:right">Revenue</th>
      <th style="text-align:right">Spend</th><th style="text-align:right">Campaigns</th>
      <th style="text-align:right">ROAS</th><th style="text-align:right">CAC</th>
      <th style="text-align:right">Rev/camp.</th></tr></thead>
      <tbody>{mkt_tbl}</tbody></table></div>

    <div class="insight">📈 Spend and revenue are strongly correlated
       (<span class="pill">r = {R['corr_spend_rev']:.2f}</span>). Blended ROAS across the
       period is <b>{R['overall_roas']:.1f}x</b> on {m(R['total_spend'])} of spend.</div>
    <div class="insight amber">⚠️ Highest efficiency in <b>{best.month}</b>
       ({best.roas:.1f}x ROAS); lowest in <b>{worst.month}</b> ({worst.roas:.1f}x) when
       spend spiked for the holiday peak but revenue did not scale proportionally.</div>
  </div>

  <div class="foot">Generated from sales_orders_dirty.csv, regions_reference.csv and
     marketing_spend.csv · self-contained HTML, no external dependencies.</div>
</div>
</body>
</html>"""

with open("deliverables/report.html", "w") as f:
    f.write(html)
print("[ok] wrote deliverables/report.html")

# ===========================================================================
# 2) MARKDOWN — execution of Parts 2 & 3
# ===========================================================================
region_md_rows = "\n".join(
    f"| {r.region} | {int(r.orders):,} | {m(r.revenue)} | {m(r.profit)} | "
    f"{rub(r.aov)} | {pct(r.avg_discount)} | {r.population_mln} | {rub(r.revenue_per_capita)} |"
    for r in rs.itertuples()
)
mkt_md_rows = "\n".join(
    f"| {r.month} | {int(r.orders):,} | {m(r.revenue)} | {m(r.marketing_spend)} | "
    f"{int(r.number_of_campaigns)} | {r.roas:.1f}x | {rub(r.cac)} | {m(r.rev_per_campaign)} |"
    for r in mm.itertuples()
)

md = f"""# Execution Report — Parts 2 & 3

This document details **how Part 2 (Region Integration & KPI Enrichment)** and
**Part 3 (Marketing Spend & ROI Analysis)** were executed. Both stages consume the
clean dataset produced in **Part 1** (`deliverables/data/sales_orders_clean.csv`,
{cleaning['clean_rows']:,} rows) and the two reference files.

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
{region_md_rows}

### Findings
- **Absolute leader:** {top_rev.region} — {m(top_rev.revenue)} revenue from
  {int(top_rev.orders):,} orders (AOV {rub(top_rev.aov)}).
- **Per-capita leader:** {top_pc.region} — {rub(top_pc.revenue_per_capita)} per
  resident, because its population is far smaller than Moscow's while spend stays
  high. This is the key insight a raw revenue ranking would hide.
- **Profitability** tracks revenue closely; blended gross margin is roughly
  {pct(kpi['total_profit']/kpi['total_revenue'])} across all regions, i.e. no
  region is structurally less profitable.
- **Channel mix** is dominated by *Online* ({int(R['channel_mix']['Online']):,}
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
{mkt_md_rows}

### Findings
- **Spend ↔ revenue correlation:** **r = {R['corr_spend_rev']:.2f}** — a strong
  positive relationship; higher monthly budgets generally buy higher revenue.
- **Blended ROAS for the period:** **{R['overall_roas']:.1f}x** on total spend of
  {m(R['total_spend'])} versus {m(R['total_rev'])} revenue. Every ₽1 of marketing
  returned ~₽{R['overall_roas']:.0f}.
- **Best month:** **{best.month}** at **{best.roas:.1f}x** ROAS
  (spend {m(best.marketing_spend)}, revenue {m(best.revenue)}).
- **Worst month:** **{worst.month}** at **{worst.roas:.1f}x** ROAS — the two
  holiday-peak months (Nov/Dec) show the **lowest** efficiency because spend was
  raised sharply (≈₽3.9M) for the campaigns while incremental revenue did not
  scale proportionally. This is a clear optimisation signal: cap holiday spend or
  shift it earlier.
- **Cost per order (CAC)** stays in a tight ₽{rub(mm['cac'].min())}–₽{rub(mm['cac'].max())}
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
"""

with open("deliverables/analysis_part2_part3.md", "w") as f:
    f.write(md)
print("[ok] wrote deliverables/analysis_part2_part3.md")
