-- name: channel_decomposition
WITH c AS (
  SELECT channel,
         COUNT(*) FILTER (month = DATE '2025-09-01') AS orders_sep,
         COUNT(*) FILTER (month = DATE '2025-10-01') AS orders_oct,
         SUM(net_revenue) FILTER (month = DATE '2025-09-01')::DOUBLE AS rev_sep,
         SUM(net_revenue) FILTER (month = DATE '2025-10-01')::DOUBLE AS rev_oct
  FROM paid_orders GROUP BY channel)
SELECT channel, orders_sep, orders_oct, orders_oct / orders_sep - 1 AS orders_pct,
       rev_sep, rev_oct, rev_oct - rev_sep AS rev_change, rev_oct / rev_sep - 1 AS rev_pct,
       rev_sep / orders_sep AS aov_sep, rev_oct / orders_oct AS aov_oct,
       (orders_oct - orders_sep) * aov_sep AS volume_effect,
       (aov_oct - aov_sep) * orders_oct AS aov_effect,
       rev_change / SUM(rev_change) OVER () AS share_of_net_change
FROM c ORDER BY rev_change;

-- name: aov_mix
-- Why did AOV rise? Channel mix (fewer low-ticket paid search orders) or larger baskets inside channels?
WITH m AS (
  SELECT channel, month, COUNT(*) AS n, SUM(net_revenue)::DOUBLE / COUNT(*) AS aov
  FROM paid_orders WHERE month IN (DATE '2025-09-01', DATE '2025-10-01') GROUP BY channel, month),
c AS (SELECT channel, month, aov, n / SUM(n) OVER (PARTITION BY month) AS share FROM m)
SELECT SUM((b.share - a.share) * a.aov) AS mix_effect, SUM(b.share * (b.aov - a.aov)) AS within_channel_effect,
       mix_effect + within_channel_effect AS aov_change
FROM c a JOIN c b ON a.channel = b.channel AND a.month = DATE '2025-09-01' AND b.month = DATE '2025-10-01';

-- name: same_months_last_year
-- Was a September to October decline normal for this store?
SELECT channel,
       COUNT(*) FILTER (month = DATE '2024-09-01') AS sep_2024, COUNT(*) FILTER (month = DATE '2024-10-01') AS oct_2024,
       oct_2024 / sep_2024 - 1 AS change_2024,
       COUNT(*) FILTER (month = DATE '2025-10-01') / COUNT(*) FILTER (month = DATE '2025-09-01') - 1 AS change_2025
FROM paid_orders GROUP BY channel ORDER BY change_2025;

-- name: region_check
-- US Census regions. A shipping or regional problem would show up as one region falling far more than the rest.
SELECT CASE WHEN ship_state IN ('NY','PA','NJ','MA') THEN 'Northeast'
            WHEN ship_state IN ('IL','OH','MI','MN') THEN 'Midwest'
            WHEN ship_state IN ('TX','FL','GA','NC','VA','TN') THEN 'South' ELSE 'West' END AS region,
       COUNT(*) FILTER (month = DATE '2025-09-01') AS orders_sep, COUNT(*) FILTER (month = DATE '2025-10-01') AS orders_oct,
       orders_oct / orders_sep - 1 AS orders_pct
FROM paid_orders GROUP BY 1 ORDER BY orders_pct;
