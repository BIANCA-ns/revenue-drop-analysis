"""Write notebooks/revenue_drop_analysis.ipynb. Run it with nbconvert (see README)."""
import nbformat as nbf
from db import ROOT

cells = []
# Dollar signs are escaped and wrapped so neither Jupyter nor GitHub reads them as math
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip().replace("$", r"<span>\$</span>")))
py = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md("""
# Why did October revenue fall?
**Larkmont Home** (fictional US home decor store, synthetic data) sold $1.2M in September 2025 and $1.1M in October.
Leadership wants to know which components changed and where to look first. Marketing says ad reach was normal. Sales suspects smaller baskets.

**Short answer.** Baskets got bigger, not smaller. The store lost 1,200 orders, 1,000 of them from Paid Search. Inside Paid Search, the Shopping
campaign kept its clicks but converted less than half as well from October 9. The data does not say why.

The SQL lives in `/sql` and runs on DuckDB. This notebook calls each query by name and adds the charts and checks.
""")
py("""
import sys
sys.path.insert(0, "../src")
import pandas as pd
import matplotlib.pyplot as plt
from db import ROOT, connect, run
from validate import checks

con = connect()
FELL, HELD, WAX, INK, GRID, WALL = "#d9663a", "#4a5818", "#d8c8ac", "#2d2720", "#e6dccb", "#fbf7f0"
plt.rcParams.update({"figure.dpi": 110, "font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#b9ab95", "figure.facecolor": WALL, "axes.facecolor": WALL, "savefig.facecolor": WALL,
                     "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlesize": 12, "xtick.color": "#6d6255", "ytick.color": "#6d6255"})
usd = lambda v: f"{'-' if v < 0 else ''}${abs(v):,.0f}"
""")
md("""
## 1. Definitions and data quality
- **Net revenue** = gross amount - discounts - refunds, on orders that were not cancelled.
- **Paid order** = any order not cancelled. A fully refunded order was paid, so it counts as an order with $0 of net revenue.
- **AOV** = net revenue / paid orders.

One row in `orders` should be one order. The raw extract breaks that rule, so I profile it before calculating anything.
""")
py('run(con, "quality_profile")')
py('run(con, "integrity_tests")')
py('run(con, "month_coverage")')
md("""
November has three days of data, so comparing it with a full month would invent a collapse. I compare September with October.

The next table shows how the answer moves when a common mistake is made. Joining orders to item lines and then summing the header amount more than doubles revenue.
""")
py('run(con, "wrong_answers").style.format({"sep_2025": "${:,.0f}", "oct_2025": "${:,.0f}", "change_usd": "${:,.0f}", "change_pct": "{:.1%}"})')
md("## 2. What changed: orders or basket size?")
py("""
monthly = run(con, "monthly_kpis")
fig, ax = plt.subplots(figsize=(9, 3.4))
labels = monthly.month.dt.strftime("%b\\n%Y").where(monthly.month.dt.month.isin([1, 9]), monthly.month.dt.strftime("%b"))
ax.bar(range(14), monthly.net_revenue / 1e6, width=.58, color=[WAX] * 12 + [HELD, FELL]); ax.set_xticks(range(14), labels)
for i in (12, 13):
    ax.annotate(f"${monthly.net_revenue[i] / 1e6:.2f}M", (i, monthly.net_revenue[i] / 1e6), xytext=(0, 5), textcoords="offset points", ha="center")
ax.set_ylim(0, 1.7); ax.set_yticks([0, .5, 1, 1.5]); ax.yaxis.set_major_formatter("${x:.1f}M"); ax.grid(axis="y", color=GRID); ax.set_axisbelow(True)
ax.set_title("Monthly net revenue, Sep 2024 to Oct 2025 (synthetic data)")
fig.tight_layout(); fig.savefig(ROOT / "images/monthly_trend.png", dpi=160); plt.show()
monthly.tail(2).round(dict(net_revenue=0, aov=2, discount_rate=4, refund_rate=4))
""")
py('run(con, "revenue_drivers").round(0)')
md("""
Fewer orders took away $144,000 and a higher AOV gave back $44,000. The smaller-basket theory does not hold.

Cancellations did not rise either, so the missing orders were not placed and then cancelled:
""")
py('run(con, "cancellation_rate")')
md("## 3. Where the orders were lost")
py("""
ch = run(con, "channel_decomposition")
fig, ax = plt.subplots(figsize=(9, 3.2))
d = ch.iloc[::-1]
ax.barh(d.channel, d.rev_change, height=.5, color=[FELL if v < 0 else HELD for v in d.rev_change])
for y, v in enumerate(d.rev_change):
    ax.annotate(f"{'+' if v > 0 else ''}{usd(v)}", (v, y), xytext=(6 if v > 0 else -6, 0), textcoords="offset points", va="center", ha="left" if v > 0 else "right")
ax.axvline(0, color="#8a8a8a", lw=1); ax.set_xlim(-125_000, 50_000); ax.xaxis.set_visible(False); ax.spines[["bottom", "left"]].set_visible(False); ax.tick_params(length=0)
ax.set_title("Change in net revenue by channel, Sep to Oct 2025 (synthetic data)")
fig.tight_layout(); fig.savefig(ROOT / "images/channel_change.png", dpi=160); plt.show()
ch.round(3)
""")
md("""
Paid Search fell by $101,000. The three smaller declines (-$27,000) and Organic Search (+$28,000) almost cancel out.

The higher AOV is only partly a mix effect. Losing low-ticket Paid Search orders lifts the average by about $1.09, and larger baskets inside each channel add $3.91:
""")
py('run(con, "aov_mix").round(2)')
md("Last year the store barely moved between the same two months, so this is not its usual autumn pattern (one prior year only):")
py('run(con, "same_months_last_year").round(3)')
py("""
from scipy.stats import chi2_contingency
region = run(con, "region_check")
p = chi2_contingency(region[["orders_sep", "orders_oct"]])[1]
print(f"Chi-square test that all four regions changed equally: p = {p:.2f}")
region.round(3)
""")
md("All four regions lost orders, and the differences between them are within chance. A regional shipping problem is an unlikely explanation.")
md("## 4. Categories")
py('run(con, "category_change").round(3)')
md("""
Lighting lost the most (-$57,900), and 70% of that came through Paid Search. Net revenue sits on the order, so it is allocated to item lines by their share of gross value.
""")
md("## 5. Calendar and market")
py('run(con, "comparable_days").round(3)')
md("October had one day more than September, so the calendar makes the drop look smaller than it was: revenue per day fell 11.3%.")
py('run(con, "industry_benchmark").round(3)')
md("""
This benchmark is **real public data** (US Census Bureau, Monthly Retail Trade, not seasonally adjusted, via FRED). In 2025 US furniture and home furnishings stores
sold 2.4% more in October than in September, and online and mail-order retailers sold 7.0% more. In the seven years shown, furniture stores never fell more than 3.8% between
these months. Larkmont is invented, so this shows how the comparison is done and says nothing about a real company.
""")
md("## 6. Inside Paid Search")
py('run(con, "campaign_funnel").round(4)')
md("""
Impressions and clicks were normal, which supports what marketing said. Shopping went from 1,500 to 870 orders on the same number of clicks.
Seasonal Promo lost 270 orders because the Columbus Day sale was shorter than the Labor Day sale.

I did not assume a date for the change. The query below tries every split of the two months and ranks them by how different conversion is before and after.
The z score only ranks dates. It is not a significance test, because the best of many splits was picked.
""")
py('run(con, "step_date_scan").round(dict(rate_before=4, rate_after=4, z=1))')
py('run(con, "shopping_before_after").round(4)')
py("""
s = run(con, "shopping_daily")
fig, axes = plt.subplots(1, 2, figsize=(11, 3.3))
for ax, col, color, title in zip(axes, ["clicks", "orders"], [HELD, FELL], ["Shopping clicks per day (synthetic data)", "Shopping orders per day (synthetic data)"]):
    ax.plot(s.date, s[col], color=color, lw=2); ax.set_ylim(0, s[col].max() * 1.15)
    ax.axvline(pd.Timestamp("2025-10-09"), color="#666666", lw=1.5, ls=(0, (4, 3)))
    ax.text(pd.Timestamp("2025-10-08"), s[col].max() * 1.08, "Oct 9", ha="right", color=INK)
    ax.set_title(title); ax.grid(axis="y", color=GRID); ax.xaxis.set_major_locator(plt.matplotlib.dates.DayLocator(bymonthday=[1, 15]))
    ax.xaxis.set_major_formatter(plt.matplotlib.dates.DateFormatter("%b %-d"))
fig.tight_layout(); fig.savefig(ROOT / "images/shopping_clicks_vs_orders.png", dpi=160); plt.show()
""")
md("**Could it be tracking only?** If a broken tag had just moved orders to another label, other sources should have jumped after October 9.")
py('run(con, "relabel_check").round(1)')
md("""
The other sources together rose by about 8 orders a day, against 27 lost by Shopping. So relabeling could explain at most about 28% of the gap, and total store orders really fell.

**Size of the gap.** If September's conversion rate and AOV had held from October 9 to 31:
""")
py('run(con, "shopping_gap").round(0)')
md("## 7. Validation\nThe same numbers recomputed in pandas from the raw CSVs, without the SQL model, plus the reference figures of the case.")
py("""
v = checks()
print(f"{v.ok.sum()} of {len(v)} checks passed")
assert v.ok.all()
v
""")
md("""
## 8. Conclusion
**Observed.** October lost $100,000 because of 1,200 fewer orders. Paid Search accounts for 1,000 of them, and Shopping conversion stepped down on October 9 while clicks held.

**Hypotheses to test, not conclusions.** Wrong price or stock in the product feed, a broken landing page or checkout step, lost conversion tracking on part of the traffic, or a competitor offer.

**Limits.** There is no session, checkout or change-log data, so the cause stays open. October refunds were still arriving when the data was pulled on November 3, so October net revenue may be slightly overstated.

**Next steps.** Match the Shopping campaign and site change logs to October 8-9, and compare add-to-cart and checkout rates for Shopping traffic before and after that date.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
for i, c in enumerate(nb.cells):
    c["id"] = f"cell-{i:02d}"
nbf.write(nb, ROOT / "notebooks" / "revenue_drop_analysis.ipynb")
