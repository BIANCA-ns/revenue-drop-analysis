-- name: campaign_funnel
WITH a AS (
  SELECT DATE_TRUNC('month', date)::DATE AS month, campaign, SUM(impressions) AS impressions, SUM(clicks) AS clicks, SUM(spend) AS spend
  FROM ads GROUP BY ALL),
o AS (
  SELECT month, campaign, COUNT(*) AS orders, SUM(net_revenue)::DOUBLE AS revenue
  FROM paid_orders WHERE channel = 'Paid Search' GROUP BY ALL),
j AS (
  SELECT month, COALESCE(campaign, 'All paid search') AS campaign, SUM(impressions)::BIGINT AS impressions, SUM(clicks)::BIGINT AS clicks,
         SUM(spend) AS spend, SUM(orders)::BIGINT AS orders, SUM(revenue) AS revenue
  FROM a JOIN o USING (month, campaign) WHERE month IN (DATE '2025-09-01', DATE '2025-10-01')
  GROUP BY GROUPING SETS ((month, campaign), (month)))
SELECT campaign, STRFTIME(month, '%b %Y') AS month, impressions, clicks, clicks / impressions AS ctr, orders,
       orders / clicks AS conversion_rate, spend, spend / orders AS cost_per_order, revenue / spend AS roas
FROM j ORDER BY campaign = 'All paid search', campaign, j.month;

-- name: shopping_before_after
-- Daily averages of the Shopping campaign around the visible step on Oct 9.
WITH p AS (
  SELECT date, clicks, spend, CASE WHEN date < '2025-10-01' THEN '1. Sep 1-30' WHEN date < '2025-10-09' THEN '2. Oct 1-8' ELSE '3. Oct 9-31' END AS period
  FROM ads WHERE campaign = 'Shopping' AND date BETWEEN '2025-09-01' AND '2025-10-31'),
o AS (SELECT order_date AS date, COUNT(*) AS orders FROM paid_orders WHERE campaign = 'Shopping' GROUP BY 1)
SELECT period, COUNT(*) AS days, AVG(clicks) AS clicks_per_day, AVG(COALESCE(orders, 0)) AS orders_per_day,
       SUM(orders) / SUM(clicks) AS conversion_rate, SUM(spend) / SUM(orders) AS cost_per_order, SUM(spend) AS spend
FROM p LEFT JOIN o USING (date) GROUP BY period ORDER BY period;

-- name: step_date_scan
-- The date was not assumed: for every possible split of Sep-Oct, compare Shopping conversion before and after.
-- The best split has the highest z score for a difference in two proportions.
WITH d AS (
  SELECT a.date, a.clicks, COALESCE(o.n, 0) AS n FROM ads a
  LEFT JOIN (SELECT order_date AS date, COUNT(*) AS n FROM paid_orders WHERE campaign = 'Shopping' GROUP BY 1) o USING (date)
  WHERE campaign = 'Shopping' AND date BETWEEN '2025-09-01' AND '2025-10-31'),
c AS (
  SELECT date AS first_day_after, SUM(n) OVER prev AS n0, SUM(clicks) OVER prev AS c0, SUM(n) OVER () AS nt, SUM(clicks) OVER () AS ct
  FROM d WINDOW prev AS (ORDER BY date ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING))
SELECT first_day_after, n0 / c0 AS rate_before, (nt - n0) / (ct - c0) AS rate_after,
       (rate_before - rate_after) / SQRT((nt / ct) * (1 - nt / ct) * (1 / c0 + 1 / (ct - c0))) AS z
FROM c WHERE n0 IS NOT NULL ORDER BY z DESC LIMIT 5;

-- name: relabel_check
-- If a broken tag had only moved orders to another label, other channels should jump after Oct 9.
SELECT CASE WHEN campaign = 'Shopping' THEN 'Paid Search: Shopping' WHEN channel = 'Paid Search' THEN 'Paid Search: other campaigns' ELSE channel END AS source,
       COUNT(*) FILTER (order_date BETWEEN '2025-10-01' AND '2025-10-08') / 8 AS per_day_oct_1_8,
       COUNT(*) FILTER (order_date BETWEEN '2025-10-09' AND '2025-10-31') / 23 AS per_day_oct_9_31,
       per_day_oct_9_31 - per_day_oct_1_8 AS change_per_day
FROM paid_orders WHERE campaign IS DISTINCT FROM 'Seasonal Promo' GROUP BY 1 ORDER BY change_per_day;

-- name: daily_series
SELECT order_date AS date, channel, COUNT(*) AS orders, SUM(net_revenue)::DOUBLE AS revenue
FROM paid_orders WHERE order_date BETWEEN '2025-09-01' AND '2025-10-31' GROUP BY ALL ORDER BY 1, 2;

-- name: shopping_daily
SELECT a.date, a.clicks, a.impressions, a.spend, COALESCE(COUNT(o.order_id), 0) AS orders
FROM ads a LEFT JOIN paid_orders o ON o.order_date = a.date AND o.campaign = a.campaign
WHERE a.campaign = 'Shopping' AND a.date BETWEEN '2025-09-01' AND '2025-10-31' GROUP BY ALL ORDER BY 1;

-- name: shopping_gap
-- Scenario, not a cause: Shopping orders and revenue if September's conversion rate and AOV had held on Oct 9-31.
WITH b AS (
  SELECT (SELECT SUM(clicks) FROM ads WHERE campaign = 'Shopping' AND date BETWEEN '2025-09-01' AND '2025-09-30') AS c0,
         (SELECT SUM(clicks) FROM ads WHERE campaign = 'Shopping' AND date BETWEEN '2025-10-09' AND '2025-10-31') AS c1,
         COUNT(*) FILTER (month = DATE '2025-09-01') AS n0,
         SUM(net_revenue) FILTER (month = DATE '2025-09-01')::DOUBLE AS r0,
         COUNT(*) FILTER (order_date BETWEEN '2025-10-09' AND '2025-10-31') AS n1,
         SUM(net_revenue) FILTER (order_date BETWEEN '2025-10-09' AND '2025-10-31')::DOUBLE AS r1
  FROM paid_orders WHERE campaign = 'Shopping')
SELECT c1 * n0 / c0 AS expected_orders, n1 AS actual_orders, expected_orders - n1 AS missing_orders,
       expected_orders * r0 / n0 AS expected_revenue, r1 AS actual_revenue, expected_revenue - r1 AS revenue_gap FROM b;
