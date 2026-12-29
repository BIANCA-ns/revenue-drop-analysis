-- Raw CSV -> clean, one row per order. Every rule here is explained in the README.
-- Engine: DuckDB. {raw} and {public} are replaced with folder paths by src/db.py.

CREATE OR REPLACE VIEW raw_orders AS
SELECT * FROM read_csv('{raw}/orders.csv', header = true, all_varchar = true);
CREATE OR REPLACE VIEW raw_items AS
SELECT * FROM read_csv('{raw}/order_items.csv', header = true,
       columns = {'order_id': 'VARCHAR', 'product_id': 'VARCHAR', 'quantity': 'INTEGER', 'unit_price': 'DECIMAL(10,2)'});
CREATE OR REPLACE VIEW raw_products AS
SELECT * FROM read_csv('{raw}/products.csv', header = true);
CREATE OR REPLACE VIEW ads AS
SELECT * FROM read_csv('{raw}/ad_performance.csv', header = true);
CREATE OR REPLACE VIEW benchmark AS
SELECT * FROM read_csv('{public}/census_retail_sep_oct.csv', header = true);

-- Grain: one row = one order, latest version only, QA orders removed, labels standardized.
CREATE OR REPLACE TABLE stg_orders AS
WITH typed AS (
    SELECT
        order_id,
        COALESCE(TRY_STRPTIME(order_date, '%Y-%m-%d'), TRY_STRPTIME(order_date, '%m/%d/%Y'))::DATE AS order_date,
        LOWER(TRIM(status)) AS status,
        CASE
            WHEN LOWER(TRIM(channel)) IN ('paid search', 'paid_search', 'cpc')          THEN 'Paid Search'
            WHEN LOWER(TRIM(channel)) IN ('organic search', 'organic_search', 'organic') THEN 'Organic Search'
            WHEN LOWER(TRIM(channel)) IN ('marketplace', 'market place')                THEN 'Marketplace'
            WHEN LOWER(TRIM(channel)) IN ('email', 'e-mail')                            THEN 'Email'
            WHEN LOWER(TRIM(channel)) IN ('direct', '(direct)')                         THEN 'Direct'
            ELSE 'UNMAPPED'
        END AS channel,
        campaign,
        customer_id,
        ship_state,
        gross_amount::DECIMAL(12,2)    AS gross_amount,
        discount_amount::DECIMAL(12,2) AS discount_amount,
        refund_amount::DECIMAL(12,2)   AS refund_amount,
        loaded_at::TIMESTAMP           AS loaded_at
    FROM raw_orders
    WHERE customer_id IS DISTINCT FROM 'TEST-QA'
)
SELECT *
FROM typed
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY loaded_at DESC) = 1;

-- A paid order is any order that was not cancelled. Fully refunded orders were paid, so they
-- still count as orders and contribute $0 of net revenue.
CREATE OR REPLACE VIEW paid_orders AS
SELECT *,
       DATE_TRUNC('month', order_date)::DATE            AS month,
       gross_amount - discount_amount - refund_amount   AS net_revenue
FROM stg_orders
WHERE status <> 'cancelled';

CREATE OR REPLACE VIEW stg_products AS
SELECT product_id, list_price,
       CASE LOWER(TRIM(category))
            WHEN 'lighting' THEN 'Lighting'
            WHEN 'rugs & textiles' THEN 'Rugs & Textiles'
            WHEN 'wall decor' THEN 'Wall Decor'
            WHEN 'candles & fragrance' THEN 'Candles & Fragrance'
            WHEN 'tabletop' THEN 'Tabletop'
            WHEN 'accent furniture' THEN 'Accent Furniture'
            ELSE 'Uncategorized'
       END AS category
FROM raw_products;

-- Net revenue lives on the order header, so it is allocated to lines by each line's share of
-- gross. The shares of one order add up to 1, so nothing is multiplied by the join.
CREATE OR REPLACE VIEW order_lines AS
SELECT o.order_id, o.month, o.order_date, o.channel, o.campaign, p.category, i.quantity,
       o.net_revenue * (i.quantity * i.unit_price)
           / SUM(i.quantity * i.unit_price) OVER (PARTITION BY o.order_id) AS net_revenue
FROM paid_orders o
JOIN raw_items i USING (order_id)
JOIN stg_products p USING (product_id);
