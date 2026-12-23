-- Completed-sales geography: delivered orders and their item merchandise
-- totals are joined to customers only after rolling items up to one row/order.
-- Returns all state totals and all city-within-state totals in one result.
-- Missing locations are labeled explicitly; city names are paired with state
-- so identically named cities in different states remain distinct.
WITH delivered_orders AS (
    SELECT order_id, customer_id
    FROM orders
    WHERE order_status = 'delivered'
),
order_merchandise AS (
    SELECT i.order_id, SUM(i.price) AS merchandise_sales
    FROM order_items AS i
    INNER JOIN delivered_orders AS d ON d.order_id = i.order_id
    GROUP BY i.order_id
),
order_sales_by_customer AS (
    SELECT
        d.order_id,
        COALESCE(NULLIF(TRIM(c.customer_state), ''), '(Unknown)') AS state,
        COALESCE(NULLIF(TRIM(c.customer_city), ''), '(Unknown)') AS city,
        COALESCE(m.merchandise_sales, 0) AS merchandise_sales
    FROM delivered_orders AS d
    INNER JOIN customers AS c ON c.customer_id = d.customer_id
    LEFT JOIN order_merchandise AS m ON m.order_id = d.order_id
),
location_totals AS (
    SELECT
        'state' AS location_level,
        state,
        NULL AS city,
        COUNT(DISTINCT order_id) AS delivered_orders,
        SUM(merchandise_sales) AS merchandise_sales
    FROM order_sales_by_customer
    GROUP BY state

    UNION ALL

    SELECT
        'city' AS location_level,
        state,
        city,
        COUNT(DISTINCT order_id) AS delivered_orders,
        SUM(merchandise_sales) AS merchandise_sales
    FROM order_sales_by_customer
    GROUP BY state, city
),
ranked_locations AS (
    SELECT
        location_level,
        state,
        city,
        delivered_orders,
        merchandise_sales,
        ROW_NUMBER() OVER (
            PARTITION BY location_level
            ORDER BY merchandise_sales DESC, state, city
        ) AS sales_rank
    FROM location_totals
)
SELECT
    location_level,
    sales_rank,
    state,
    city,
    delivered_orders,
    ROUND(merchandise_sales, 2) AS merchandise_sales
FROM ranked_locations
ORDER BY location_level, sales_rank;
