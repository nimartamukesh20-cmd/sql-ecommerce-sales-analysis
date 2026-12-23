-- Completed-sales scope: orders whose status is delivered.
-- Merchandise sales are the sum of order_items.price; freight and payment
-- values are excluded. Average order value is merchandise sales / delivered
-- orders, including any delivered order with no item rows in the denominator.
-- Order items are rolled up before joining to orders to keep one row per order.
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
delivered_order_totals AS (
    SELECT
        d.order_id,
        c.customer_unique_id,
        COALESCE(m.merchandise_sales, 0) AS merchandise_sales
    FROM delivered_orders AS d
    INNER JOIN customers AS c ON c.customer_id = d.customer_id
    LEFT JOIN order_merchandise AS m ON m.order_id = d.order_id
)
SELECT
    COUNT(*) AS total_delivered_orders,
    ROUND(SUM(merchandise_sales), 2) AS merchandise_sales,
    COUNT(DISTINCT customer_unique_id) AS unique_customers,
    ROUND(SUM(merchandise_sales) / NULLIF(COUNT(*), 0), 2)
        AS average_merchandise_order_value
FROM delivered_order_totals;
