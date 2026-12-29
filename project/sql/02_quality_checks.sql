-- name: quality_profile
-- What was wrong in the raw extract, and how many rows each rule touched.
SELECT * FROM (VALUES
  (1, 'Raw order rows',                               (SELECT COUNT(*) FROM raw_orders),                               'starting point'),
  (2, 'Repeated rows for an order_id already present', (SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders),    'keep latest loaded_at'),
  (3, 'Internal QA orders',                           (SELECT COUNT(*) FROM raw_orders WHERE customer_id = 'TEST-QA'), 'remove'),
  (4, 'Clean orders, one row each',                   (SELECT COUNT(*) FROM stg_orders),                               'result'),
  (5, 'Cancelled orders among them',                  (SELECT COUNT(*) FROM stg_orders WHERE status = 'cancelled'),    'exclude from revenue and orders'),
  (6, 'Rows dated MM/DD/YYYY',                        (SELECT COUNT(*) FROM raw_orders WHERE order_date LIKE '%/%'),   'parse both formats'),
  (7, 'Rows with a non-standard channel label',       (SELECT COUNT(*) FROM raw_orders WHERE channel NOT IN ('Paid Search','Organic Search','Marketplace','Email','Direct')), 'map to 5 channels'),
  (8, 'Item lines without an order',                  (SELECT COUNT(*) FROM raw_items i ANTI JOIN raw_orders o USING (order_id)), 'drop through inner join'),
  (9, 'Products without a category',                  (SELECT COUNT(*) FROM raw_products WHERE category IS NULL),      'report as Uncategorized'),
  (10, 'Orders without customer_id (guest checkout)', (SELECT COUNT(*) FROM stg_orders WHERE customer_id IS NULL),     'keep, no customer metric is used')
) AS t(step, item, row_count, treatment) ORDER BY step;

-- name: integrity_tests
-- Each test must return 0.
SELECT 'Duplicate order_id after cleaning' AS test, COUNT(*) - COUNT(DISTINCT order_id) AS failures FROM stg_orders
UNION ALL SELECT 'Dates that could not be parsed', COUNT(*) FROM stg_orders WHERE order_date IS NULL
UNION ALL SELECT 'Channels not mapped', COUNT(*) FROM stg_orders WHERE channel = 'UNMAPPED'
UNION ALL SELECT 'Orders with no item lines', COUNT(*) FROM (SELECT order_id FROM stg_orders ANTI JOIN raw_items USING (order_id))
UNION ALL SELECT 'Header gross differs from item total', COUNT(*) FROM (
    SELECT o.order_id FROM stg_orders o JOIN raw_items i USING (order_id)
    GROUP BY o.order_id, o.gross_amount HAVING ABS(o.gross_amount - SUM(i.quantity * i.unit_price)) > 0.005)
UNION ALL SELECT 'Negative net revenue', COUNT(*) FROM paid_orders WHERE net_revenue < 0;

-- name: month_coverage
-- November holds 3 days only, so it is left out of every monthly comparison.
SELECT month, COUNT(DISTINCT order_date) AS days_with_orders, DAY(LAST_DAY(month)) AS days_in_month,
       COUNT(DISTINCT order_date) = DAY(LAST_DAY(month)) AS complete
FROM paid_orders GROUP BY month ORDER BY month DESC LIMIT 3;

-- name: wrong_answers
-- What the same question returns when a common mistake is made.
WITH base AS (
  SELECT 'Correct definition' AS method, 1 AS ord, month, SUM(net_revenue) AS revenue FROM paid_orders GROUP BY month
  UNION ALL
  SELECT 'Header amount summed after joining items', 2, o.month, SUM(o.net_revenue)
  FROM paid_orders o JOIN raw_items i USING (order_id) GROUP BY o.month
  UNION ALL
  SELECT 'Cancelled orders included', 3, DATE_TRUNC('month', order_date)::DATE, SUM(gross_amount - discount_amount - refund_amount)
  FROM stg_orders GROUP BY 3
  UNION ALL
  SELECT 'Gross instead of net', 4, month, SUM(gross_amount) FROM paid_orders GROUP BY month
  UNION ALL
  SELECT 'Raw file: duplicates, QA and cancelled kept', 5,
         DATE_TRUNC('month', COALESCE(TRY_STRPTIME(order_date, '%Y-%m-%d'), TRY_STRPTIME(order_date, '%m/%d/%Y')))::DATE,
         SUM(gross_amount::DOUBLE - discount_amount::DOUBLE - refund_amount::DOUBLE)
  FROM raw_orders GROUP BY 3
)
SELECT method,
       SUM(revenue) FILTER (month = DATE '2025-09-01')::DOUBLE AS sep_2025,
       SUM(revenue) FILTER (month = DATE '2025-10-01')::DOUBLE AS oct_2025,
       (oct_2025 - sep_2025) AS change_usd,
       oct_2025 / sep_2025 - 1 AS change_pct
FROM base GROUP BY method, ord ORDER BY ord;
