# Why did October revenue fall?

A sales investigation for **Larkmont Home**, a fictional US home decor store. Built with **SQL (DuckDB) and Python**. The company data is synthetic; the market benchmark is real US Census data.

**[Open the interactive dashboard](https://bianca-ns.github.io/revenue-drop-analysis/web/)**

[![Dashboard page with candles that show revenue by month](project/images/dashboard-1-drop.png)](https://bianca-ns.github.io/revenue-drop-analysis/web/)

**Question.** Net revenue fell from $1.2M in September 2025 to $1.1M in October. What changed, and where should the team look first?

**Answer.** The store took 1,200 fewer orders, while average order value rose. Paid Search lost 1,000 of those orders. Inside it, the Shopping campaign kept its clicks, but its conversion rate fell from 3.4% to 1.5% starting October 9.

**Recommendation.** Audit the Shopping campaign before Black Friday and review its budget until the cause is known. The data shows when and where orders were lost, not why.

## Where to look

| If you have | Open |
|---|---|
| 1 minute | [One-page summary (PDF)](project/reports/executive_summary.pdf) |
| 5 minutes | [Full write-up: scope, metric definitions, data, limits](project/README.md) |
| 10 minutes | [Notebook with the analysis and outputs](project/notebooks/revenue_drop_analysis.ipynb) |
| Time for the code | [SQL queries](project/sql) and [validation, 36 of 36 checks passed](project/reports/validation.md) |

## Folders

- `project/` has the analysis: SQL, Python, notebook, data, reports and images.
- `web/` has the source of the [interactive dashboard](https://bianca-ns.github.io/revenue-drop-analysis/web/), a single HTML file.

To rebuild everything, run the commands in [Run it](project/README.md#run-it) from inside `project/`.
