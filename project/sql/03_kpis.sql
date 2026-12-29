-- name: monthly_kpis
SELECT month, COUNT(*) AS orders, SUM(net_revenue)::DOUBLE AS net_revenue,
       SUM(net_revenue)::DOUBLE / COUNT(*) AS aov,
       SUM(discount_amount)::DOUBLE / SUM(gross_amount)::DOUBLE AS discount_rate,
       SUM(refund_amount)::DOUBLE / SUM(gross_amount - discount_amount)::DOUBLE AS refund_rate
FROM paid_orders WHERE month <= DATE '2025-10-01'
GROUP BY month ORDER BY month;

-- name: cancellation_rate
SELECT DATE_TRUNC('month', order_date)::DATE AS month, COUNT(*) AS all_orders,
       COUNT(*) FILTER (status = 'cancelled') AS cancelled,
       cancelled / all_orders AS cancellation_rate
FROM stg_orders WHERE order_date BETWEEN '2025-09-01' AND '2025-10-31' GROUP BY 1 ORDER BY 1;

-- name: revenue_drivers
-- Revenue = orders x AOV. Volume is valued at September AOV, AOV at October orders, so the two
-- effects add up to the whole change with no residual.
WITH k AS (
  SELECT COUNT(*) FILTER (month = DATE '2025-09-01') AS n0, COUNT(*) FILTER (month = DATE '2025-10-01') AS n1,
         SUM(net_revenue) FILTER (month = DATE '2025-09-01')::DOUBLE AS r0,
         SUM(net_revenue) FILTER (month = DATE '2025-10-01')::DOUBLE AS r1
  FROM paid_orders)
SELECT (n1 - n0) * r0 / n0 AS order_volume_effect, (r1 / n1 - r0 / n0) * n1 AS aov_effect, r1 - r0 AS total_change FROM k;
