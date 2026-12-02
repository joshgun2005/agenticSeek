"""
Parts 2 & 3 - Analysis, Charting and Deliverable Generation
-----------------------------------------------------------
Loads the cleaned dataset (Part 1) and the two reference files, then:

  Part 2  Region integration & KPI enrichment
          (join sales <-> regions_reference for population-adjusted metrics)
  Part 3  Marketing spend & ROI analysis
          (join monthly sales <-> marketing_spend)

It renders self-contained SVG charts and writes the two required deliverables:
  deliverables/report.html              (HTML report: Part 1 + dashboards)
  deliverables/analysis_part2_part3.md  (written execution of Parts 2 & 3)
"""

from __future__ import annotations
import json
import os
import pandas as pd
import numpy as np

CLEAN_CSV = "deliverables/data/sales_orders_clean.csv"
REGIONS_CSV = "/tmp/arena-coding-uploads/regions_reference.csv"
MARKETING_CSV = "/tmp/arena-coding-uploads/marketing_spend.csv"
CLEANING_JSON = "deliverables/data/cleaning_report.json"
OUT_HTML = "deliverables/report.html"
OUT_MD = "deliverables/analysis_part2_part3.md"

os.makedirs("deliverables", exist_ok=True)

# ---------------------------------------------------------------------------
# Small SVG chart helpers (no external dependencies -> fully offline HTML)
# ---------------------------------------------------------------------------

def _svg_bar_vertical(labels, values, *, w=760, h=320, color="#4f7cff",
                      y_fmt=lambda v: f"{v:,.0f}", title=""):
    pad_l, pad_r, pad_t, pad_b = 60, 20, 40, 90
    plot_w, plot_h = w - pad_l - pad_r, h - pad_t - pad_b
    vmax = max(values) * 1.15 or 1
    n = len(labels)
    bw = plot_w / n * 0.62
    gap = plot_w / n
    parts = [f'<text x="{w/2}" y="22" font-size="15" font-weight="700" '
             f'text-anchor="middle" fill="#1f2937">{title}</text>']
    # y gridlines
    for i in range(5):
        yv = vmax * i / 4
        y = pad_t + plot_h - (yv / vmax) * plot_h
        parts.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w-pad_r}" y2="{y:.1f}" '
                     f'stroke="#e5e7eb"/>')
        parts.append(f'<text x="{pad_l-8}" y="{y+4:.1f}" font-size="10" '
                     f'text-anchor="end" fill="#6b7280">{y_fmt(yv)}</text>')
    for i, (lab, val) in enumerate(zip(labels, values)):
        x = pad_l + gap * i + (gap - bw) / 2
        bh = (val / vmax) * plot_h
        y = pad_t + plot_h - bh
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" '
                     f'rx="3" fill="{color}"/>')
        parts.append(f'<text x="{x+bw/2:.1f}" y="{y-5:.1f}" font-size="10" '
                     f'text-anchor="middle" fill="#374151">{y_fmt(val)}</text>')
        # rotated x label
        lx = x + bw / 2
        ly = pad_t + plot_h + 14
        parts.append(f'<text x="{lx:.1f}" y="{ly}" font-size="10" '
                     f'text-anchor="end" fill="#6b7280" '
                     f'transform="rotate(-35 {lx:.1f} {ly})">{lab}</text>')
    return ("<svg viewBox='0 0 {w} {h}' width='100%' xmlns='http://www.w3.org/2000/svg'>"
            "{body}</svg>").format(w=w, h=h, body="".join(parts))


def _svg_bar_horizontal(labels, values, *, w=760, h=360, color="#10b981",
                        val_fmt=lambda v: f"{v:,.0f}"):
    pad_l, pad_r, pad_t, pad_b = 160, 80, 20, 20
    plot_w = w - pad_l - pad_r
    n = len(labels)
    row_h = (h - pad_t - pad_b) / n
    vmax = max(values) * 1.05 or 1
    parts = []
    for i, (lab, val) in enumerate(zip(labels, values)):
        y = pad_t + row_h * i + row_h * 0.15
        bh = row_h * 0.7
        bw = (val / vmax) * plot_w
        parts.append(f'<text x="{pad_l-10}" y="{y+bh/2+4:.1f}" font-size="12" '
                     f'text-anchor="end" fill="#374151">{lab}</text>')
        parts.append(f'<rect x="{pad_l}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" '
                     f'rx="3" fill="{color}"/>')
        parts.append(f'<text x="{pad_l+bw+8:.1f}" y="{y+bh/2+4:.1f}" font-size="11" '
                     f'fill="#374151">{val_fmt(val)}</text>')
    return ("<svg viewBox='0 0 {w} {h}' width='100%' xmlns='http://www.w3.org/2000/svg'>"
            "{body}</svg>").format(w=w, h=h, body="".join(parts))


def _svg_dual_line(xlabels, y1, y2, *, w=760, h=340,
                   color1="#4f7cff", color2="#f59e0b", lab1="", lab2=""):
    pad_l, pad_r, pad_t, pad_b = 70, 70, 30, 70
    plot_w, plot_h = w - pad_l - pad_r, h - pad_t - pad_b
    m1, m2 = max(y1) * 1.1 or 1, max(y2) * 1.1 or 1
    n = len(xlabels)
    x = lambda i: pad_l + (plot_w * i / (n - 1)) if n > 1 else pad_l
    parts = [f'<text x="{pad_l}" y="18" font-size="12" fill="{color1}">'
             f'■ {lab1}</text>',
             f'<text x="{pad_l+110}" y="18" font-size="12" fill="{color2}">'
             f'■ {lab2}</text>']
    # grid
    for i in range(5):
        y = pad_t + plot_h - (plot_h * i / 4)
        parts.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w-pad_r}" y2="{y:.1f}" '
                     f'stroke="#eef0f4"/>')
        parts.append(f'<text x="{pad_l-8}" y="{y+4:.1f}" font-size="9" '
                     f'text-anchor="end" fill="{color1}">{m1*i/4:,.0f}</text>')
        parts.append(f'<text x="{w-pad_r+8}" y="{y+4:.1f}" font-size="9" '
                     f'fill="{color2}">{m2*i/4:,.0f}</text>')
    for i, lab in enumerate(xlabels):
        if i % 2 == 0:
            parts.append(f'<text x="{x(i):.1f}" y="{pad_t+plot_h+16:.1f}" font-size="9" '
                         f'text-anchor="middle" fill="#6b7280">{lab}</text>')
    p1 = " ".join(f"{x(i):.1f},{pad_t+plot_h-(v/m1)*plot_h:.1f}" for i, v in enumerate(y1))
    p2 = " ".join(f"{x(i):.1f},{pad_t+plot_h-(v/m2)*plot_h:.1f}" for i, v in enumerate(y2))
    parts.append(f'<polyline points="{p1}" fill="none" stroke="{color1}" '
                 f'stroke-width="2.5"/>')
    parts.append(f'<polyline points="{p2}" fill="none" stroke="{color2}" '
                 f'stroke-width="2.5"/>')
    return ("<svg viewBox='0 0 {w} {h}' width='100%' xmlns='http://www.w3.org/2000/svg'>"
            "{body}</svg>").format(w=w, h=h, body="".join(parts))


def _svg_donut(labels, values, *, w=360, h=320, colors=None):
    colors = colors or ["#4f7cff", "#10b981", "#f59e0b", "#ef4444",
                        "#8b5cf6", "#06b6d4", "#84cc16", "#f43f5e"]
    total = sum(values) or 1
    cx, cy, r = w / 2, h / 2, 110
    parts = [f'<text x="{cx}" y="20" font-size="14" font-weight="700" '
             f'text-anchor="middle" fill="#1f2937">Channel mix</text>']
    ang = 0.0
    for i, (lab, val) in enumerate(zip(labels, values)):
        frac = val / total
        a0 = ang * 2 * np.pi
        a1 = (ang + frac) * 2 * np.pi
        ang += frac
        x0, y0 = cx + r * np.sin(a0), cy - r * np.cos(a0)
        x1, y1 = cx + r * np.sin(a1), cy - r * np.cos(a1)
        large = 1 if frac > 0.5 else 0
        parts.append(f'<path d="M {cx} {cy} L {x0:.1f} {y0:.1f} A {r} {r} 0 {large} 1 '
                     f'{x1:.1f} {y1:.1f} Z" fill="{colors[i % len(colors)]}"/>')
        # legend
        ly = 30 + i * 22
        parts.append(f'<rect x="10" y="{ly}" width="12" height="12" '
                     f'fill="{colors[i % len(colors)]}"/>')
        parts.append(f'<text x="28" y="{ly+10}" font-size="11" fill="#374151">'
                     f'{lab} ({frac*100:.1f}%)</text>')
    return ("<svg viewBox='0 0 {w} {h}' width='100%' xmlns='http://www.w3.org/2000/svg'>"
            "{body}</svg>").format(w=w, h=h, body="".join(parts))


# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
df = pd.read_csv(CLEAN_CSV, parse_dates=["date"])
regions = pd.read_csv(REGIONS_CSV)
mkt = pd.read_csv(MARKETING_CSV, parse_dates=["month"])
mkt["month"] = mkt["month"].dt.to_period("M").astype(str)
cleaning = json.load(open(CLEANING_JSON))

R = {}  # results bag shared by HTML + markdown

# ===========================================================================
# PART 2 - Region integration & KPI enrichment
# ===========================================================================
sales = df.merge(regions, on="region", how="left")
assert sales["population_mln"].isna().sum() == 0, "unmatched region!"

region_stats = (sales.groupby("region")
                .agg(orders=("revenue", "size"),
                     revenue=("revenue", "sum"),
                     profit=("gross_margin_profit", "sum"),
                     avg_discount=("discount", "mean"),
                     avg_price=("price", "mean"))
                .reset_index())
region_stats = region_stats.merge(regions, on="region", how="left")
region_stats["aov"] = region_stats["revenue"] / region_stats["orders"]
region_stats["revenue_per_capita"] = (region_stats["revenue"] /
                                      (region_stats["population_mln"] * 1_000_000))
region_stats = region_stats.sort_values("revenue", ascending=False).reset_index(drop=True)

cat_region = (sales.pivot_table(index="region", columns="category",
                                values="revenue", aggfunc="sum", fill_value=0)
              .sort_values("Electronics", ascending=False))

channel_mix = sales["channel"].value_counts()
cat_mix = sales["category"].value_counts()

R["region_stats"] = region_stats
R["cat_region"] = cat_region
R["channel_mix"] = channel_mix
R["cat_mix"] = cat_mix
R["top_region_rev"] = region_stats.iloc[0]
R["top_region_pc"] = region_stats.sort_values("revenue_per_capita", ascending=False).iloc[0]
R["top_region_profit"] = region_stats.sort_values("profit", ascending=False).iloc[0]

# ===========================================================================
# PART 3 - Marketing spend & ROI analysis
# ===========================================================================
monthly = (df.groupby("month")
           .agg(orders=("revenue", "size"),
                revenue=("revenue", "sum"),
                profit=("gross_margin_profit", "sum"))
           .reset_index())
mkt_monthly = monthly.merge(mkt, on="month", how="left")
mkt_monthly["roas"] = mkt_monthly["revenue"] / mkt_monthly["marketing_spend"]
mkt_monthly["cac"] = mkt_monthly["marketing_spend"] / mkt_monthly["orders"]
mkt_monthly["rev_per_campaign"] = mkt_monthly["revenue"] / mkt_monthly["number_of_campaigns"]
mkt_monthly = mkt_monthly.sort_values("month").reset_index(drop=True)

corr_spend_rev = mkt_monthly["marketing_spend"].corr(mkt_monthly["revenue"])
best_roas = mkt_monthly.sort_values("roas", ascending=False).iloc[0]
worst_roas = mkt_monthly.sort_values("roas").iloc[0]
total_spend = mkt_monthly["marketing_spend"].sum()
total_rev = mkt_monthly["revenue"].sum()
overall_roas = total_rev / total_spend

R["mkt_monthly"] = mkt_monthly
R["corr_spend_rev"] = corr_spend_rev
R["best_roas"] = best_roas
R["worst_roas"] = worst_roas
R["total_spend"] = total_spend
R["total_rev"] = total_rev
R["overall_roas"] = overall_roas

# ===========================================================================
# PART 1 summary numbers (for HTML header)
# ===========================================================================
total_revenue = df["revenue"].sum()
total_orders = len(df)
total_profit = df["gross_margin_profit"].sum()
avg_aov = total_revenue / total_orders
avg_disc = df["discount"].mean()
date_min, date_max = df["date"].min(), df["date"].max()
n_customers = df["customer_id"].nunique()
R["kpi"] = dict(total_revenue=total_revenue, total_orders=total_orders,
                total_profit=total_profit, avg_aov=avg_aov, avg_disc=avg_disc,
                date_min=str(date_min.date()), date_max=str(date_max.date()),
                n_customers=n_customers,
                n_regions=df["region"].nunique(), n_categories=df["category"].nunique(),
                n_channels=df["channel"].nunique())

print("Part 2 region leaders:")
print(region_stats[["region", "orders", "revenue", "profit", "aov",
                    "revenue_per_capita"]].round(2).to_string(index=False))
print("\nPart 3 marketing:")
print(mkt_monthly.round(2).to_string(index=False))
print(f"\ncorr(spend,revenue)={corr_spend_rev:.3f}  overall ROAS={overall_roas:.2f}")

# ---------------------------------------------------------------------------
# Build charts
# ---------------------------------------------------------------------------
rs = region_stats
chart_rev_region = _svg_bar_vertical(
    rs["region"].tolist(), rs["revenue"].tolist(),
    title="Total Revenue by Region", color="#4f7cff",
    y_fmt=lambda v: f"{v/1e6:.1f}M")
chart_pc_region = _svg_bar_vertical(
    rs.sort_values("revenue_per_capita", ascending=False)["region"].tolist(),
    rs.sort_values("revenue_per_capita", ascending=False)["revenue_per_capita"].tolist(),
    title="Revenue per Capita (₽/person)", color="#8b5cf6",
    y_fmt=lambda v: f"{v:.0f}")
chart_cat = _svg_bar_horizontal(
    cat_mix.index.tolist(), cat_mix.values.tolist(),
    color="#10b981",
    val_fmt=lambda v: f"{v/1e6:.1f}M")
chart_channel = _svg_donut(channel_mix.index.tolist(), channel_mix.values.tolist())
chart_dual = _svg_dual_line(
    mkt_monthly["month"].tolist(),
    mkt_monthly["revenue"].tolist(),
    mkt_monthly["marketing_spend"].tolist(),
    lab1="Monthly revenue (₽)", lab2="Marketing spend (₽)")
chart_roas = _svg_bar_vertical(
    mkt_monthly["month"].tolist(), mkt_monthly["roas"].tolist(),
    title="Return on Ad Spend (ROAS) by Month", color="#f59e0b",
    y_fmt=lambda v: f"{v:.1f}x")

R["charts"] = dict(rev_region=chart_rev_region, pc_region=chart_pc_region,
                   cat=chart_cat, channel=chart_channel, dual=chart_dual,
                   roas=chart_roas)

# Persist the analysed objects for the markdown builder
import pickle
with open("deliverables/data/_analysis.pkl", "wb") as f:
    pickle.dump(R, f)

print("\n[ok] analysis complete; charts + objects ready.")
