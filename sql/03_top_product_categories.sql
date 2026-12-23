-- Top 10 product categories by merchandise sales from delivered orders.
-- Each order-item is counted once; payment and review tables are not joined.
-- English translation is preferred, with the original category retained as
-- a fallback. Null or blank source categories are grouped as Uncategorized.
WITH delivered_item_sales AS (
    SELECT
        i.order_id,
        i.product_id,
        i.price
    FROM order_items AS i
    INNER JOIN orders AS o ON o.order_id = i.order_id
    WHERE o.order_status = 'delivered'
),
category_sales AS (
    SELECT
        COALESCE(
            NULLIF(TRIM(t.product_category_name_english), ''),
            NULLIF(TRIM(p.product_category_name), ''),
            '(Uncategorized)'
        ) AS category_name,
        COALESCE(NULLIF(TRIM(p.product_category_name), ''), '(Uncategorized)')
            AS original_category_name,
        COUNT(*) AS items_sold,
        COUNT(DISTINCT s.order_id) AS delivered_orders,
        SUM(s.price) AS merchandise_sales
    FROM delivered_item_sales AS s
    INNER JOIN products AS p ON p.product_id = s.product_id
    LEFT JOIN product_category_translation AS t
        ON t.product_category_name = p.product_category_name
    GROUP BY
        COALESCE(
            NULLIF(TRIM(t.product_category_name_english), ''),
            NULLIF(TRIM(p.product_category_name), ''),
            '(Uncategorized)'
        ),
        COALESCE(NULLIF(TRIM(p.product_category_name), ''), '(Uncategorized)')
)
SELECT
    category_name,
    original_category_name,
    items_sold,
    delivered_orders,
    ROUND(merchandise_sales, 2) AS merchandise_sales
FROM category_sales
ORDER BY merchandise_sales DESC, category_name
LIMIT 10;
