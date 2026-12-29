# Why did October revenue fall?

A sales investigation for **Larkmont Home**, a fictional US home decor store that sells on its website and on a marketplace. Built with **SQL (DuckDB) and Python**.

> The company and its data are synthetic. The only real data is the US Census retail benchmark in `data/public`.

![Candles show revenue by month](images/dashboard-1-drop.png)

## The question

Net revenue fell from $1.2M in September 2025 to $1.1M in October. Leadership needs an explanation before a planning meeting: which components changed, and where should the team look first? Marketing says ad reach was normal. Sales suspects smaller baskets.

## The answer

- The store took **1,200 fewer orders** (-12%). Average order value **rose** from $120 to $125, so baskets are not the problem.
- **Paid Search** lost 1,000 of those orders and $101,000. Gains in Organic Search roughly offset the smaller declines elsewhere.
- Inside Paid Search, the **Shopping campaign** kept its clicks, but from **October 9** its conversion rate fell from 3.4% to 1.5%.
- The data shows when and where orders were lost. It **does not show why**.

**Recommendation:** audit the Shopping campaign (feed, landing pages, checkout, tags) before Black Friday, and review its budget until the cause is known. The one-page version is in [reports/executive_summary.pdf](reports/executive_summary.pdf).

## The dashboard

Three pages, each with one question. The charts borrow objects from the store.

| Page | Question | How to read it |
|---|---|---|
| The drop | Why did revenue fall? | Each candle is a month. Switch between revenue, orders and order value |
| The channel | Where did it go? | The lower a lamp hangs, the more revenue that channel lost. Click one to see its categories |
| The campaign | What changed on October 9? | Clicks stay level while orders drop |

![Lamps show revenue lost by channel](images/dashboard-2-channel.png)
![Shopping clicks and orders by day](images/dashboard-3-campaign.png)

## Scope and definitions

| Term | Definition |
|---|---|
| Net revenue | Gross amount - discounts - refunds, on orders that were not cancelled |
| Paid order | Any order not cancelled. A fully refunded order counts as an order with $0 of net revenue |
| AOV | Net revenue / paid orders |
| Volume effect | Change in orders x September AOV |
| AOV effect | Change in AOV x October orders. The two effects add up to the total change |
| Category revenue | Order net revenue split across item lines by their share of gross value |

Refunds are booked to the month of the order. The comparison is September against October 2025. November is excluded because the extract has only three days of it.

## Data

| File | One row is | Origin |
|---|---|---|
| `data/raw/orders.csv` | one export of an order | synthetic |
| `data/raw/order_items.csv` | one product line in an order | synthetic |
| `data/raw/products.csv` | one product | synthetic |
| `data/raw/ad_performance.csv` | one campaign on one day | synthetic |
| `data/public/census_retail_sep_oct.csv` | one industry in one month | US Census Bureau via FRED, see [SOURCES.md](data/public/SOURCES.md) |

The raw files contain planted problems that the SQL handles:

| Problem | Treatment |
|---|---|
| 2,166 repeated order rows, some from before a refund or cancellation | keep the latest version by `loaded_at` |
| 36 internal QA orders | remove |
| Several spellings of each channel, such as `cpc` and `paid_search` | map to five channels |
| Two date formats | parse both |
| 45 item lines without an order | drop |
| 1 product without a category | show as Uncategorized |

### What comes from the brief and what I assumed

This project adapts a practice brief written for a different market. The brief sets the two monthly totals, the order counts and AOV, and the order counts for Paid and Organic Search. I kept those figures, in US dollars.

I added the rest: the revenue split by channel and category, the three smaller channels, campaigns and ad data, states, the 12 earlier months, and the data problems. The October 9 change is also something I built into the data, so finding it shows the method and is not a discovery about a real business.

The brief compares October with November. I moved it to September and October because November includes Black Friday, and a November decline would be odd for a US retailer.

## Validation

`src/validate.py` recomputes the headline and channel numbers in pandas from the raw CSVs, without the SQL model, and compares them with the reference figures of the brief. It also checks that channels, categories and drivers add up to -$100,000. All 36 checks pass: [reports/validation.md](reports/validation.md).

## Run it

```bash
pip install -r requirements.txt
python src/generate_data.py     # rebuilds data/raw with a fixed seed
python src/validate.py          # 36 checks
python src/build_dashboard.py   # writes ../web/index.html
python src/build_notebook.py && jupyter nbconvert --to notebook --execute --inplace notebooks/revenue_drop_analysis.ipynb
```

Open `../web/index.html` in a browser. It is one file and needs no server. The fonts load from Google Fonts, with a standard fallback offline.

## Files

```
sql/          staging model, quality checks and analysis queries
notebooks/    the full analysis with outputs
../web/       interactive HTML dashboard
reports/      one-page summary and validation results
src/          data generator, validation and build scripts
images/       charts for the README and portfolio page
```

## Limits and next step

- There is no session, checkout or change-log data, so the cause of the conversion drop stays open.
- October refunds were still arriving when the data was pulled on November 3.
- The market benchmark covers whole industries and is not seasonally adjusted.

Next, I would match campaign and site change logs to October 8 and 9, and compare add-to-cart and checkout rates for Shopping traffic before and after.
