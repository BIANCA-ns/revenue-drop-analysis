"""Generate the synthetic dataset for the Larkmont Home revenue-drop case.

EVERYTHING THIS SCRIPT WRITES IS SYNTHETIC. Larkmont Home is a fictional company.
Fixed seed -> the same files every run.

How it works
------------
1. Order counts and net revenue for Sep and Oct 2025 are fixed by channel (TARGETS).
   The totals are the reference figures of the case brief; the split by channel is a
   design assumption, except paid and organic search order counts, which the brief gives.
2. Baskets are sampled product by product. A single "price tilt" per channel-month is
   solved by bisection so average basket value lands on target; the last few dollars are
   absorbed by order discounts so totals reconcile to the cent.
3. The 12 earlier months (Sep 2024 - Aug 2025) use a seasonal index and are not forced.
4. Realistic data-quality defects are injected last (see inject_defects).
"""
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 20251103
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
rng = np.random.default_rng(SEED)

# ---------------------------------------------------------------- targets
# channel: (orders, net revenue USD)
TARGETS = {
    "2025-09": {"Paid Search": (4000, 440_000), "Organic Search": (3000, 375_000),
                "Marketplace": (1500, 168_000), "Email": (800, 116_000), "Direct": (700, 101_000)},
    "2025-10": {"Paid Search": (3000, 339_000), "Organic Search": (3100, 403_000),
                "Marketplace": (1300, 150_800), "Email": (750, 111_750), "Direct": (650, 95_450)},
}
PAID_CAMPAIGNS = {
    "2025-09": {"Shopping": 1500, "Brand": 1000, "Non-Brand": 900, "Seasonal Promo": 600},
    "2025-10": {"Shopping": 870, "Brand": 980, "Non-Brand": 820, "Seasonal Promo": 330},
}
SHOPPING_BREAK = pd.Timestamp("2025-10-09")   # conversion of the Shopping campaign steps down
SHOPPING_ORDERS_BEFORE_BREAK = 384            # Oct 1-8, i.e. 48 a day against 50 a day in September

BASE = {"Paid Search": 3700, "Organic Search": 2750, "Marketplace": 1400, "Email": 760, "Direct": 690}
SEASON = {"2024-09": .95, "2024-10": .96, "2024-11": 1.38, "2024-12": 1.30, "2025-01": .84,
          "2025-02": .82, "2025-03": .93, "2025-04": .92, "2025-05": 1.00, "2025-06": .95,
          "2025-07": .97, "2025-08": 1.02}
CAMPAIGN_SHARE = {"Shopping": .38, "Brand": .25, "Non-Brand": .23, "Seasonal Promo": .14}
PROMO_DAYS = {"2024-09": ("2024-09-01", "2024-09-07"), "2024-10": ("2024-10-11", "2024-10-14"),
              "2024-11": ("2024-11-27", "2024-11-30"), "2024-12": ("2024-12-01", "2024-12-04"),
              "2025-01": ("2025-01-17", "2025-01-20"), "2025-02": ("2025-02-14", "2025-02-17"),
              "2025-03": ("2025-03-20", "2025-03-24"), "2025-04": ("2025-04-17", "2025-04-21"),
              "2025-05": ("2025-05-23", "2025-05-26"), "2025-06": ("2025-06-19", "2025-06-22"),
              "2025-07": ("2025-07-03", "2025-07-06"), "2025-08": ("2025-08-28", "2025-08-31"),
              "2025-09": ("2025-09-01", "2025-09-07"), "2025-10": ("2025-10-10", "2025-10-13")}
DOW = np.array([1.10, 1.03, 1.00, .97, .90, .94, 1.06])   # Mon..Sun

# category: (share of demand, low list price, high list price)
CATEGORIES = {"Lighting": (.20, 35, 260), "Rugs & Textiles": (.20, 30, 320), "Wall Decor": (.18, 25, 180),
              "Candles & Fragrance": (.18, 14, 48), "Tabletop": (.14, 12, 90), "Accent Furniture": (.10, 80, 420)}
SHOPPING_LIFT = {"Lighting": 2.6, "Rugs & Textiles": 1.3, "Accent Furniture": .8,
                 "Wall Decor": .8, "Candles & Fragrance": .4, "Tabletop": .5}
STATES = {"CA": 12, "TX": 9, "FL": 7, "NY": 6, "PA": 4, "IL": 4, "OH": 3.5, "GA": 3.3, "NC": 3.2, "MI": 3,
          "NJ": 2.8, "VA": 2.6, "WA": 2.4, "AZ": 2.2, "MA": 2.1, "TN": 2.1, "CO": 1.8, "MN": 1.7, "OR": 1.3, "UT": 1}


def make_products():
    rows = []
    for cat, (_, lo, hi) in CATEGORIES.items():
        prices = np.sort(np.exp(rng.uniform(np.log(lo), np.log(hi), 20)))
        rows += [(cat, round(p) - .01) for p in prices]
    df = pd.DataFrame(rows, columns=["category", "list_price"])
    df.insert(0, "product_id", [f"P{i:04d}" for i in range(1, len(df) + 1)])
    return df


PRODUCTS = make_products()
PRICE = PRODUCTS.list_price.to_numpy()
CAT_WEIGHT = PRODUCTS.category.map(lambda c: CATEGORIES[c][0] / 20).to_numpy()
LIFT = PRODUCTS.category.map(SHOPPING_LIFT).to_numpy()


def day_weights(month, campaign):
    days = pd.date_range(f"{month}-01", periods=pd.Period(month).days_in_month)
    w = DOW[days.dayofweek].copy()
    lo, hi = map(pd.Timestamp, PROMO_DAYS[month])
    promo = (days >= lo) & (days <= hi)
    if campaign == "Seasonal Promo":
        w = w * promo
    else:
        w = w * np.where(promo, 1.12, 1.0)
    if month == "2024-11":                       # Black Friday week for every channel
        w = w * np.where(days >= "2024-11-25", 2.2, 1)
    if month == "2024-12":                       # Cyber Monday, then shipping cut-off
        w = w * np.where(days <= "2024-12-15", 1.7, .7)
    return days, w / w.sum()


def pick_dates(month, campaign, n):
    days, p = day_weights(month, campaign)
    if month == "2025-10" and campaign == "Shopping":
        before = np.asarray(days < SHOPPING_BREAK)
        a = rng.choice(days[before], SHOPPING_ORDERS_BEFORE_BREAK, p=p[before] / p[before].sum())
        b = rng.choice(days[~before], n - SHOPPING_ORDERS_BEFORE_BREAK, p=p[~before] / p[~before].sum())
        return np.concatenate([a, b])
    return rng.choice(days, n, p=p)


def build_group(month, channel, n, target):
    """Orders + items for one channel-month. Returns (orders, items)."""
    if channel == "Paid Search":
        split = PAID_CAMPAIGNS.get(month) or {c: int(round(n * s)) for c, s in CAMPAIGN_SHARE.items()}
        n = sum(split.values())
        campaign = np.repeat(list(split), list(split.values()))
        dates = np.concatenate([pick_dates(month, c, k) for c, k in split.items()])
    else:
        campaign = np.full(n, None, dtype=object)
        dates = pick_dates(month, channel, n)

    lines = rng.choice([1, 2, 3, 4], n, p=[.56, .28, .11, .05])
    owner = np.repeat(np.arange(n), lines)
    qty = rng.choice([1, 2, 3], len(owner), p=[.86, .11, .03])
    u = rng.random(len(owner))
    is_shop = campaign[owner] == "Shopping"

    promo = campaign == "Seasonal Promo"
    pct = np.where(rng.random(n) < np.where(promo, .9, .32), rng.choice([.10, .15, .20], n, p=[.5, .3, .2]), 0.0)
    r = rng.random(n)
    refund_share = np.where(r < .018, 1.0, np.where(r < .045, rng.uniform(.2, .6, n), 0.0))

    def basket(tilt):
        idx = np.empty(len(owner), int)
        for shop in (True, False):
            w = CAT_WEIGHT * (LIFT if shop else 1) * (PRICE / 80) ** tilt
            m = is_shop == shop
            idx[m] = np.searchsorted(np.cumsum(w / w.sum()), u[m]).clip(0, len(PRICE) - 1)
        gross = np.round(np.bincount(owner, PRICE[idx] * qty, n), 2)
        disc = np.round(gross * pct, 2)
        refund = np.round((gross - disc) * refund_share, 2)
        return idx, gross, disc, refund, (gross - disc - refund).sum()

    if target is None:
        idx, gross, disc, refund, _ = basket(-0.52)
    else:
        lo, hi = -3.0, 3.0
        for _ in range(45):
            mid = (lo + hi) / 2
            if basket(mid)[-1] < target:
                lo = mid
            else:
                hi = mid
        idx, gross, disc, refund, net = basket(hi)
        # close the remaining few dollars through discounts, in cents
        cents = int(round((net - target) * 100))
        pool = np.flatnonzero((pct > 0) & (refund == 0))
        step, extra = divmod(abs(cents), len(pool))
        adj = np.full(len(pool), step)
        adj[:extra] += 1
        disc[pool] = np.round(disc[pool] + np.sign(cents) * adj / 100, 2)
        assert (disc >= 0).all() and round((gross - disc - refund).sum(), 2) == target

    orders = pd.DataFrame({"order_date": pd.to_datetime(dates), "channel": channel, "campaign": campaign,
                           "gross_amount": gross, "discount_amount": disc, "refund_amount": refund})
    orders["status"] = np.select([refund_share == 1, refund_share > 0],
                                 ["refunded", "partially_refunded"], "completed")
    items = pd.DataFrame({"owner": owner, "product_id": PRODUCTS.product_id.to_numpy()[idx],
                          "quantity": qty, "unit_price": PRICE[idx]})
    return orders, items


def add_cancelled(orders, items, rate):
    """Clone the shape of random valid orders as cancelled ones (they keep their amounts)."""
    k = int(round(len(orders) * rate))
    pick = rng.choice(len(orders), k, replace=False)
    extra = orders.iloc[pick].copy()
    extra["status"], extra["refund_amount"] = "cancelled", 0.0
    clones = [items[items.owner == p].assign(owner=len(orders) + j) for j, p in enumerate(pick)]
    return pd.concat([orders, extra], ignore_index=True), pd.concat([items, *clones], ignore_index=True)


def build_clean():
    all_orders, all_items, offset = [], [], 0
    months = list(SEASON) + list(TARGETS)
    plan = [(m, ch, *(TARGETS[m][ch] if m in TARGETS else
             (int(round(BASE[ch] * SEASON[m] * rng.normal(1, .02))), None))) for m in months for ch in BASE]
    for month, ch, n, target in plan:
        o, i = build_group(month, ch, n, target)
        o, i = add_cancelled(o, i, rng.uniform(.037, .044))
        i["owner"] += offset
        offset += len(o)
        all_orders.append(o)
        all_items.append(i)
    # Nov 1-3 2025: the extract was pulled mid-month, so November is incomplete
    for ch, n in {"Paid Search": 300, "Organic Search": 310, "Marketplace": 130, "Email": 75, "Direct": 65}.items():
        o, i = build_group("2025-10", ch, n, None) if ch != "Paid Search" else build_group("2025-08", ch, n, None)
        o["order_date"] = rng.choice(pd.date_range("2025-11-01", "2025-11-03"), len(o))
        i["owner"] += offset
        offset += len(o)
        all_orders.append(o)
        all_items.append(i)
    orders, items = pd.concat(all_orders, ignore_index=True), pd.concat(all_items, ignore_index=True)

    # sort by date, then number the orders
    rank = orders.order_date.argsort(kind="stable").to_numpy()
    new_id = np.empty(len(orders), int)
    new_id[rank] = np.arange(len(orders))
    orders["order_id"] = [f"LH{100000 + i}" for i in new_id]
    items["order_id"] = orders.order_id.to_numpy()[items.owner]
    orders = orders.sort_values("order_id", ignore_index=True)
    items = items.drop(columns="owner").sort_values("order_id", kind="stable", ignore_index=True)

    cust = rng.integers(1, 62_000, len(orders))
    orders["customer_id"] = [f"C{c:06d}" for c in cust]
    p = np.array(list(STATES.values())) / sum(STATES.values())
    orders["ship_state"] = rng.choice(list(STATES), len(orders), p=p)
    orders["loaded_at"] = orders.order_date + pd.Timedelta(days=1, hours=5)
    return orders, items


def inject_defects(orders, items, products):
    o, it, pr = orders.copy(), items.copy(), products.copy()
    o.loc[rng.random(len(o)) < .06, "customer_id"] = None                       # guest checkout

    # 1. the same order exported twice: exact re-exports, and older versions before a refund/cancellation
    exact = o.sample(frac=.006, random_state=1)
    changed = o[o.status != "completed"].sample(frac=.12, random_state=2).copy()
    o.loc[changed.index, "loaded_at"] += pd.Timedelta(days=6)
    changed["status"], changed["refund_amount"] = "completed", 0.0
    # 2. internal QA orders
    qa_days = pd.date_range("2024-09-05", "2025-10-30", periods=36).normalize()
    qa = pd.DataFrame({"order_id": [f"LHTEST{i:03d}" for i in range(36)], "order_date": qa_days, "status": "completed",
                       "channel": "Direct", "customer_id": "TEST-QA", "gross_amount": 999.0, "discount_amount": 0.0,
                       "refund_amount": 0.0, "ship_state": "CA", "loaded_at": qa_days + pd.Timedelta(days=1, hours=5)})
    o = pd.concat([o, exact, changed, qa], ignore_index=True).sort_values(["loaded_at", "order_id"], ignore_index=True)

    # 3. channel labels typed differently by each source system
    variants = {"Paid Search": ["paid_search", "PAID SEARCH", "cpc"], "Organic Search": ["organic", "organic_search"],
                "Marketplace": ["marketplace ", "Market Place"], "Email": ["email", "e-mail"], "Direct": ["direct", "(direct)"]}
    hit = np.flatnonzero(rng.random(len(o)) < .09)
    o.loc[hit, "channel"] = [rng.choice(variants[c]) for c in o.channel.iloc[hit]]
    # 4. two date formats
    iso = o.order_date.dt.strftime("%Y-%m-%d")
    o["order_date"] = np.where(rng.random(len(o)) < .05, o.order_date.dt.strftime("%m/%d/%Y"), iso)
    # 5. item lines whose order does not exist
    orphan = it.sample(45, random_state=3).copy()
    orphan["order_id"] = [f"LH9{i:05d}" for i in range(45)]
    it = pd.concat([it, orphan], ignore_index=True)
    # 6. messy or missing product categories
    pr.loc[[3, 27, 64], "category"] = ["LIGHTING", "rugs & textiles", " Candles & Fragrance"]
    pr.loc[[91], "category"] = None
    return o, it, pr


def make_ads():
    """Daily Google Ads-style export. Clicks and impressions stay normal; only orders per click change."""
    rows = []
    cvr = {"Shopping": .0333, "Brand": .0625, "Non-Brand": .030, "Seasonal Promo": .045}
    ctr = {"Shopping": .011, "Brand": .085, "Non-Brand": .024, "Seasonal Promo": .021}
    cpc = {"Shopping": .74, "Brand": .52, "Non-Brand": 1.12, "Seasonal Promo": .88}
    for month in list(SEASON) + list(TARGETS):
        for c, share in CAMPAIGN_SHARE.items():
            if month in TARGETS:
                clicks = {"2025-09": {"Shopping": 45000, "Brand": 16000, "Non-Brand": 30000, "Seasonal Promo": 13300},
                          "2025-10": {"Shopping": 44600, "Brand": 15800, "Non-Brand": 28700, "Seasonal Promo": 7700}}[month][c]
            else:
                clicks = BASE["Paid Search"] * SEASON[month] * share / cvr[c]
            days, w = day_weights(month, c)
            daily = np.round(clicks * w * rng.normal(1, .035, len(days))).astype(int)
            reach = 1.06 if month == "2025-10" and c != "Seasonal Promo" else 1.0
            imp = np.round(daily / ctr[c] * reach * rng.normal(1, .03, len(days))).astype(int)
            cost = np.round(daily * cpc[c] * rng.normal(1, .03, len(days)), 2)
            rows.append(pd.DataFrame({"date": days, "campaign": c, "impressions": imp, "clicks": daily, "spend": cost}))
    ads = pd.concat(rows)
    return ads[ads.clicks > 0].sort_values(["date", "campaign"], ignore_index=True)


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    orders, items = build_clean()
    raw_o, raw_i, raw_p = inject_defects(orders, items, PRODUCTS)
    cols = ["order_id", "order_date", "status", "channel", "customer_id", "gross_amount", "discount_amount",
            "refund_amount", "campaign", "ship_state", "loaded_at"]
    raw_o[cols].to_csv(RAW / "orders.csv", index=False)
    raw_i[["order_id", "product_id", "quantity", "unit_price"]].to_csv(RAW / "order_items.csv", index=False)
    raw_p.to_csv(RAW / "products.csv", index=False)
    make_ads().to_csv(RAW / "ad_performance.csv", index=False)
    print({p.name: f"{p.stat().st_size / 1e6:.1f} MB" for p in sorted(RAW.glob("*.csv"))})


if __name__ == "__main__":
    main()
