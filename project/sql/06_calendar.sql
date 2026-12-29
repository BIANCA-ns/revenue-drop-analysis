-- name: comparable_days
-- October has one more day and a different weekday mix. Three ways to put the months on equal terms.
WITH d AS (
  SELECT order_date, month, COUNT(*) AS orders, SUM(net_revenue)::DOUBLE AS revenue,
         COUNT(*) FILTER (campaign IS DISTINCT FROM 'Seasonal Promo') AS orders_np,
         COALESCE(SUM(net_revenue) FILTER (campaign IS DISTINCT FROM 'Seasonal Promo'), 0)::DOUBLE AS revenue_np
  FROM paid_orders WHERE month IN (DATE '2025-09-01', DATE '2025-10-01') GROUP BY ALL),
s AS (
  SELECT 'Calendar month' AS basis, 1 AS ord, month, SUM(revenue) AS revenue, SUM(orders) AS orders FROM d GROUP BY month
  UNION ALL SELECT 'Average per day', 2, month, AVG(revenue), AVG(orders) FROM d GROUP BY month
  UNION ALL SELECT 'Same 28 weekdays (Sep 3-30 vs Oct 1-28)', 3, month, SUM(revenue), SUM(orders) FROM d
            WHERE order_date BETWEEN '2025-09-03' AND '2025-09-30' OR order_date BETWEEN '2025-10-01' AND '2025-10-28' GROUP BY month
  UNION ALL SELECT 'Average per day, without the holiday promo campaign', 4, month, AVG(revenue_np), AVG(orders_np) FROM d GROUP BY month)
SELECT basis, MAX(revenue) FILTER (MONTH(month) = 9) AS rev_sep, MAX(revenue) FILTER (MONTH(month) = 10) AS rev_oct,
       rev_oct / rev_sep - 1 AS rev_pct,
       MAX(orders) FILTER (MONTH(month) = 10) / MAX(orders) FILTER (MONTH(month) = 9) - 1 AS orders_pct
FROM s GROUP BY basis, ord ORDER BY ord;

-- name: industry_benchmark
-- Real public data (US Census Bureau via FRED), not seasonally adjusted. Never mixed with company data.
SELECT YEAR(month) AS year,
       MAX(sales_usd_millions) FILTER (series_id = 'MRTSSM442USN' AND MONTH(month) = 10)
         / MAX(sales_usd_millions) FILTER (series_id = 'MRTSSM442USN' AND MONTH(month) = 9) - 1 AS furniture_home_stores,
       MAX(sales_usd_millions) FILTER (series_id = 'MRTSSM4541USN' AND MONTH(month) = 10)
         / MAX(sales_usd_millions) FILTER (series_id = 'MRTSSM4541USN' AND MONTH(month) = 9) - 1 AS online_and_mail_order
FROM benchmark GROUP BY 1 ORDER BY 1;
