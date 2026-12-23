-- Repeat purchase rate among customers with at least one delivered order.
-- customer_unique_id identifies the individual; customer_id is an order-level
-- record and is not used to define a person. Repeat means 2+ delivered orders.
WITH delivered_orders_per_person AS (
    SELECT
        c.customer_unique_id,
        COUNT(DISTINCT o.order_id) AS delivered_order_count
    FROM orders AS o
    INNER JOIN customers AS c ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
)
SELECT
    COUNT(*) AS unique_customers_with_delivered_orders,
    SUM(CASE WHEN delivered_order_count >= 2 THEN 1 ELSE 0 END)
        AS repeat_customers,
    SUM(CASE WHEN delivered_order_count = 1 THEN 1 ELSE 0 END)
        AS one_time_customers,
    ROUND(
        100.0 * SUM(CASE WHEN delivered_order_count = 1 THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0),
        2
    ) AS one_time_customer_percentage,
    ROUND(
        100.0 * SUM(CASE WHEN delivered_order_count >= 2 THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0),
        2
    ) AS repeat_customer_percentage
FROM delivered_orders_per_person;
