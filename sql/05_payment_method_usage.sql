-- Payment-method frequency for delivered orders only.
-- A payment row is one recorded payment sequence, not one order. The share is
-- the method's share of payment rows; orders using a method are also reported.
-- Payment values can include freight and are intentionally not labeled sales.
WITH delivered_payments AS (
    SELECT
        p.order_id,
        COALESCE(NULLIF(TRIM(p.payment_type), ''), '(Unknown)') AS payment_method
    FROM order_payments AS p
    INNER JOIN orders AS o ON o.order_id = p.order_id
    WHERE o.order_status = 'delivered'
),
method_counts AS (
    SELECT
        payment_method,
        COUNT(*) AS payment_rows,
        COUNT(DISTINCT order_id) AS delivered_orders_using_method
    FROM delivered_payments
    GROUP BY payment_method
)
SELECT
    payment_method,
    payment_rows,
    delivered_orders_using_method,
    ROUND(
        100.0 * payment_rows / NULLIF(SUM(payment_rows) OVER (), 0),
        2
    ) AS payment_row_share_pct
FROM method_counts
ORDER BY payment_rows DESC, payment_method;
