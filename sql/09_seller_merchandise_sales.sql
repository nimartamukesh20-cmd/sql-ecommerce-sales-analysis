-- All sellers ranked by merchandise sales from delivered orders.
-- Each order-item is counted once; freight, payments and reviews are excluded.
-- Sellers with no delivered item sales remain in the output with zero sales.
WITH delivered_seller_sales AS (
    SELECT
        i.seller_id,
        COUNT(*) AS delivered_items,
        COUNT(DISTINCT i.order_id) AS delivered_orders,
        SUM(i.price) AS merchandise_sales
    FROM order_items AS i
    INNER JOIN orders AS o ON o.order_id = i.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY i.seller_id
),
seller_totals AS (
    SELECT
        s.seller_id,
        s.seller_city,
        s.seller_state,
        COALESCE(d.delivered_items, 0) AS delivered_items,
        COALESCE(d.delivered_orders, 0) AS delivered_orders,
        COALESCE(d.merchandise_sales, 0) AS merchandise_sales
    FROM sellers AS s
    LEFT JOIN delivered_seller_sales AS d ON d.seller_id = s.seller_id
)
SELECT
    ROW_NUMBER() OVER (
        ORDER BY merchandise_sales DESC, seller_id
    ) AS sales_rank,
    seller_id,
    seller_city,
    seller_state,
    delivered_items,
    delivered_orders,
    ROUND(merchandise_sales, 2) AS merchandise_sales
FROM seller_totals
ORDER BY sales_rank;
