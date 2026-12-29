-- name: category_change
SELECT category,
       SUM(net_revenue) FILTER (month = DATE '2025-09-01')::DOUBLE AS rev_sep,
       SUM(net_revenue) FILTER (month = DATE '2025-10-01')::DOUBLE AS rev_oct,
       rev_oct - rev_sep AS rev_change, rev_oct / rev_sep - 1 AS rev_pct,
       (SUM(net_revenue) FILTER (month = DATE '2025-10-01' AND channel = 'Paid Search')
        - SUM(net_revenue) FILTER (month = DATE '2025-09-01' AND channel = 'Paid Search'))::DOUBLE AS paid_search_change,
       rev_change - paid_search_change AS other_channels_change
FROM order_lines GROUP BY category ORDER BY rev_change;

-- name: channel_category
SELECT channel, category,
       SUM(net_revenue) FILTER (month = DATE '2025-09-01')::DOUBLE AS rev_sep,
       SUM(net_revenue) FILTER (month = DATE '2025-10-01')::DOUBLE AS rev_oct
FROM order_lines GROUP BY ALL ORDER BY channel, category;
