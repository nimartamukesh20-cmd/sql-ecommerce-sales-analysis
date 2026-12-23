-- Completed-sales scope: delivered orders, assigned to purchase month.
-- Excludes the first and last calendar months represented by delivered-order
-- purchase timestamps because those months are only partially observed.
-- Sales are merchandise only (order_items.price), not freight or payments.
WITH RECURSIVE delivered_orders AS (
    SELECT order_id, order_purchase_timestamp
    FROM orders
    WHERE order_status = 'delivered'
),
reporting_bounds AS (
    SELECT
        date(MIN(order_purchase_timestamp), 'start of month', '+1 month')
            AS first_full_month,
        date(MAX(order_purchase_timestamp), 'start of month')
            AS last_full_month_exclusive
    FROM delivered_orders
),
month_calendar(sales_month) AS (
    SELECT first_full_month
    FROM reporting_bounds
    WHERE first_full_month < last_full_month_exclusive

    UNION ALL

    SELECT date(c.sales_month, '+1 month')
    FROM month_calendar AS c
    CROSS JOIN reporting_bounds AS b
    WHERE date(c.sales_month, '+1 month') < b.last_full_month_exclusive
),
order_merchandise AS (
    SELECT i.order_id, SUM(i.price) AS merchandise_sales
    FROM order_items AS i
    INNER JOIN delivered_orders AS d ON d.order_id = i.order_id
    GROUP BY i.order_id
),
monthly_totals AS (
    SELECT
        date(d.order_purchase_timestamp, 'start of month') AS sales_month,
        COUNT(*) AS delivered_orders,
        SUM(COALESCE(m.merchandise_sales, 0)) AS merchandise_sales
    FROM delivered_orders AS d
    LEFT JOIN order_merchandise AS m ON m.order_id = d.order_id
    CROSS JOIN reporting_bounds AS b
    WHERE date(d.order_purchase_timestamp, 'start of month')
              >= b.first_full_month
      AND date(d.order_purchase_timestamp, 'start of month')
              < b.last_full_month_exclusive
    GROUP BY date(d.order_purchase_timestamp, 'start of month')
)
SELECT
    c.sales_month,
    COALESCE(m.delivered_orders, 0) AS delivered_orders,
    ROUND(COALESCE(m.merchandise_sales, 0), 2) AS merchandise_sales
FROM month_calendar AS c
LEFT JOIN monthly_totals AS m ON m.sales_month = c.sales_month
ORDER BY c.sales_month;
