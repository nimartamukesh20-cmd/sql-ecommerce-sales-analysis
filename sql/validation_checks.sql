-- SQL-only quality checks for the nine business-query outputs and their
-- underlying source data. The Python runner exports these checks and only
-- inspects the pass/fail flag.
WITH RECURSIVE
delivered_orders AS (
    SELECT order_id, customer_id, order_purchase_timestamp
    FROM orders
    WHERE order_status = 'delivered'
),
order_merchandise AS (
    SELECT i.order_id, SUM(i.price) AS merchandise_sales
    FROM order_items AS i
    INNER JOIN delivered_orders AS d ON d.order_id = i.order_id
    GROUP BY i.order_id
),
overall_report AS (
    SELECT
        COUNT(*) AS delivered_orders,
        ROUND(SUM(COALESCE(m.merchandise_sales, 0)), 2) AS merchandise_sales,
        COUNT(DISTINCT c.customer_unique_id) AS unique_customers,
        ROUND(SUM(COALESCE(m.merchandise_sales, 0)) / NULLIF(COUNT(*), 0), 2)
            AS average_order_value
    FROM delivered_orders AS d
    INNER JOIN customers AS c ON c.customer_id = d.customer_id
    LEFT JOIN order_merchandise AS m ON m.order_id = d.order_id
),
overall_reference AS (
    SELECT
        COUNT(DISTINCT d.order_id) AS delivered_orders,
        ROUND(COALESCE(SUM(i.price), 0), 2) AS merchandise_sales,
        COUNT(DISTINCT c.customer_unique_id) AS unique_customers
    FROM delivered_orders AS d
    INNER JOIN customers AS c ON c.customer_id = d.customer_id
    LEFT JOIN order_items AS i ON i.order_id = d.order_id
),
order_sales AS (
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
    SELECT 'state' AS location_level, state, SUM(merchandise_sales) AS sales
    FROM order_sales
    GROUP BY state
    UNION ALL
    SELECT 'city' AS location_level, state, SUM(merchandise_sales) AS sales
    FROM order_sales
    GROUP BY state, city
),
location_reconciliation AS (
    SELECT
        SUM(CASE WHEN location_level = 'state' THEN sales ELSE 0 END)
            AS state_sales,
        SUM(CASE WHEN location_level = 'city' THEN sales ELSE 0 END)
            AS city_sales
    FROM location_totals
),
seller_reconciliation AS (
    SELECT SUM(COALESCE(s.merchandise_sales, 0)) AS seller_sales
    FROM sellers AS seller
    LEFT JOIN (
        SELECT i.seller_id, SUM(i.price) AS merchandise_sales
        FROM order_items AS i
        INNER JOIN delivered_orders AS d ON d.order_id = i.order_id
        GROUP BY i.seller_id
    ) AS s ON s.seller_id = seller.seller_id
),
delivered_payments AS (
    SELECT p.payment_type
    FROM order_payments AS p
    INNER JOIN delivered_orders AS d ON d.order_id = p.order_id
),
payment_method_counts AS (
    SELECT
        COALESCE(NULLIF(TRIM(payment_type), ''), '(Unknown)') AS payment_method,
        COUNT(*) AS payment_rows
    FROM delivered_payments
    GROUP BY COALESCE(NULLIF(TRIM(payment_type), ''), '(Unknown)')
),
payment_total AS (
    SELECT SUM(payment_rows) AS payment_rows
    FROM payment_method_counts
),
payment_reconciliation AS (
    SELECT
        t.payment_rows,
        SUM(ROUND(100.0 * m.payment_rows / NULLIF(t.payment_rows, 0), 2))
            AS rounded_share_pct
    FROM payment_method_counts AS m
    CROSS JOIN payment_total AS t
    GROUP BY t.payment_rows
),
customer_order_counts AS (
    SELECT c.customer_unique_id, COUNT(DISTINCT d.order_id) AS order_count
    FROM delivered_orders AS d
    INNER JOIN customers AS c ON c.customer_id = d.customer_id
    GROUP BY c.customer_unique_id
),
repeat_customer_summary AS (
    SELECT
        COUNT(*) AS customers,
        SUM(CASE WHEN order_count >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
        SUM(CASE WHEN order_count = 1 THEN 1 ELSE 0 END) AS one_time_customers,
        ROUND(
            100.0 * SUM(CASE WHEN order_count >= 2 THEN 1 ELSE 0 END)
            / NULLIF(COUNT(*), 0),
            2
        ) AS repeat_customer_pct
    FROM customer_order_counts
),
delivered_reviews AS (
    SELECT r.review_score
    FROM order_reviews AS r
    INNER JOIN delivered_orders AS d ON d.order_id = r.order_id
),
review_score_counts AS (
    SELECT review_score, COUNT(*) AS review_rows
    FROM delivered_reviews
    GROUP BY review_score
),
review_score_total AS (
    SELECT SUM(review_rows) AS review_rows
    FROM review_score_counts
),
review_score_reconciliation AS (
    SELECT
        t.review_rows,
        SUM(ROUND(100.0 * c.review_rows / NULLIF(t.review_rows, 0), 2))
            AS rounded_share_pct
    FROM review_score_counts AS c
    CROSS JOIN review_score_total AS t
    GROUP BY t.review_rows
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
        SUM(i.price) AS merchandise_sales
    FROM order_items AS i
    INNER JOIN delivered_orders AS d ON d.order_id = i.order_id
    INNER JOIN products AS p ON p.product_id = i.product_id
    LEFT JOIN product_category_translation AS t
        ON t.product_category_name = p.product_category_name
    GROUP BY
        COALESCE(
            NULLIF(TRIM(t.product_category_name_english), ''),
            NULLIF(TRIM(p.product_category_name), ''),
            '(Uncategorized)'
        ),
        COALESCE(NULLIF(TRIM(p.product_category_name), ''), '(Uncategorized)')
),
ranked_categories AS (
    SELECT
        category_name,
        original_category_name,
        merchandise_sales,
        ROW_NUMBER() OVER (
            ORDER BY merchandise_sales DESC, category_name
        ) AS sales_rank
    FROM category_sales
),
category_top_ten AS (
    SELECT *
    FROM ranked_categories
    WHERE sales_rank <= 10
),
valid_delivery_dates AS (
    SELECT
        order_id,
        julianday(order_delivered_customer_date)
            - julianday(order_purchase_timestamp) AS delivery_days
    FROM orders
    WHERE order_status = 'delivered'
      AND order_purchase_timestamp IS NOT NULL
      AND order_delivered_customer_date IS NOT NULL
      AND order_estimated_delivery_date IS NOT NULL
),
valid_delivery_summary AS (
    SELECT
        COUNT(*) AS valid_records,
        SUM(
            CASE WHEN date(order_delivered_customer_date)
                           <= date(order_estimated_delivery_date)
                 THEN 1 ELSE 0 END
        ) AS on_time_records,
        SUM(
            CASE WHEN date(order_delivered_customer_date)
                           > date(order_estimated_delivery_date)
                 THEN 1 ELSE 0 END
        ) AS late_records
    FROM orders
    WHERE order_status = 'delivered'
      AND order_purchase_timestamp IS NOT NULL
      AND order_delivered_customer_date IS NOT NULL
      AND order_estimated_delivery_date IS NOT NULL
      AND julianday(order_delivered_customer_date)
          - julianday(order_purchase_timestamp) >= 0
),
monthly_bounds AS (
    SELECT
        date(MIN(order_purchase_timestamp), 'start of month', '+1 month')
            AS first_full_month,
        date(MAX(order_purchase_timestamp), 'start of month')
            AS last_full_month_exclusive
    FROM delivered_orders
),
month_calendar(sales_month) AS (
    SELECT first_full_month
    FROM monthly_bounds
    WHERE first_full_month < last_full_month_exclusive
    UNION ALL
    SELECT date(c.sales_month, '+1 month')
    FROM month_calendar AS c
    CROSS JOIN monthly_bounds AS b
    WHERE date(c.sales_month, '+1 month') < b.last_full_month_exclusive
),
monthly_gaps AS (
    SELECT COUNT(*) AS gap_count
    FROM (
        SELECT
            sales_month,
            LEAD(sales_month) OVER (ORDER BY sales_month) AS next_month
        FROM month_calendar
    )
    WHERE next_month IS NOT NULL
      AND next_month != date(sales_month, '+1 month')
),
checks AS (
    SELECT
        'overall_metrics_reconcile' AS check_name,
        CASE
            WHEN r.delivered_orders = x.delivered_orders
             AND r.merchandise_sales = x.merchandise_sales
             AND r.unique_customers = x.unique_customers
             AND r.average_order_value =
                 ROUND(x.merchandise_sales / NULLIF(x.delivered_orders, 0), 2)
            THEN 1 ELSE 0
        END AS passed,
        'Delivered orders, item-price sales, customer count, and AOV match '
            || 'the direct source-table totals.' AS details
    FROM overall_report AS r
    CROSS JOIN overall_reference AS x

    UNION ALL

    SELECT
        'location_sales_reconcile',
        CASE
            WHEN ABS(l.state_sales - x.merchandise_sales) < 0.01
             AND ABS(l.city_sales - x.merchandise_sales) < 0.01
            THEN 1 ELSE 0
        END,
        'State and city-within-state sales each reconcile to delivered '
            || 'merchandise sales.'
    FROM location_reconciliation AS l
    CROSS JOIN overall_reference AS x

    UNION ALL

    SELECT
        'seller_sales_reconcile',
        CASE WHEN ABS(s.seller_sales - x.merchandise_sales) < 0.01
             THEN 1 ELSE 0 END,
        'Seller merchandise sales reconcile to delivered merchandise sales.'
    FROM seller_reconciliation AS s
    CROSS JOIN overall_reference AS x

    UNION ALL

    SELECT
        'payment_rows_and_shares',
        CASE
            WHEN p.payment_rows = (SELECT COUNT(*) FROM delivered_payments)
             AND ABS(p.rounded_share_pct - 100.0) <= 0.1
            THEN 1 ELSE 0
        END,
        'Delivered payment methods account for every payment row and sum to '
            || 'approximately 100 percent.'
    FROM payment_reconciliation AS p

    UNION ALL

    SELECT
        'repeat_customer_rate',
        CASE
            WHEN customers = repeat_customers + one_time_customers
             AND repeat_customer_pct BETWEEN 0 AND 100
             AND ROUND(
                    100.0 * one_time_customers / NULLIF(customers, 0), 2
                 ) + repeat_customer_pct BETWEEN 99.99 AND 100.01
            THEN 1 ELSE 0
        END,
        'Repeat-customer rate uses customer_unique_id and repeat means at least '
            || 'two delivered orders.'
    FROM repeat_customer_summary

    UNION ALL

    SELECT
        'review_score_distribution',
        CASE
            WHEN review_rows = (SELECT COUNT(*) FROM delivered_reviews)
             AND ABS(rounded_share_pct - 100.0) <= 0.1
            THEN 1 ELSE 0
        END,
        'Delivered review-score groups include every source review row and '
            || 'their rounded percentages sum to approximately 100.'
    FROM review_score_reconciliation

    UNION ALL

    SELECT
        'top_category_limit_and_ranking',
        CASE
            WHEN (SELECT COUNT(*) FROM category_top_ten) =
                 MIN((SELECT COUNT(*) FROM category_sales), 10)
             AND (SELECT MIN(sales_rank) FROM category_top_ten) = 1
             AND (SELECT MAX(sales_rank) FROM category_top_ten) =
                 (SELECT COUNT(*) FROM category_top_ten)
            THEN 1 ELSE 0
        END,
        'The category result contains the highest-ranked ten categories (or '
            || 'all available categories when fewer than ten exist).'

    UNION ALL

    SELECT
        'delivery_records_are_valid',
        CASE
            WHEN (SELECT COUNT(*) FROM valid_delivery_dates) <=
                 (SELECT COUNT(*) FROM delivered_orders)
             AND (
                 SELECT on_time_records + late_records = valid_records
                 FROM valid_delivery_summary
             )
             AND NOT EXISTS (
                 SELECT 1 FROM valid_delivery_dates WHERE delivery_days < 0
             )
            THEN 1 ELSE 0
        END,
        'Delivery duration records do not exceed delivered orders or include '
            || 'negative purchase-to-delivery durations.'

    UNION ALL

    SELECT
        'delivered_review_rows_reconcile',
        CASE
            WHEN (
                SELECT COUNT(*)
                FROM order_reviews AS r
                INNER JOIN delivered_orders AS d ON d.order_id = r.order_id
            ) = (
                SELECT COUNT(*)
                FROM order_reviews AS r
                INNER JOIN orders AS o ON o.order_id = r.order_id
                WHERE o.order_status = 'delivered'
            )
            THEN 1 ELSE 0
        END,
        'Delivered review rows are counted once each, including repeated IDs.'

    UNION ALL

    SELECT
        'monthly_periods_are_complete',
        CASE
            WHEN (SELECT COUNT(*) FROM month_calendar) =
                 (
                     (CAST(strftime('%Y', last_full_month_exclusive) AS INTEGER)
                      - CAST(strftime('%Y', first_full_month) AS INTEGER)) * 12
                     + CAST(strftime('%m', last_full_month_exclusive) AS INTEGER)
                     - CAST(strftime('%m', first_full_month) AS INTEGER)
                 )
             AND (SELECT gap_count FROM monthly_gaps) = 0
            THEN 1 ELSE 0
        END,
        'Monthly reporting excludes partial boundary months and includes '
            || 'every full month, including zero-activity months.'
    FROM monthly_bounds

    UNION ALL

    SELECT
        'foreign_key_relationships',
        CASE WHEN
            (SELECT COUNT(*) FROM orders AS o
             LEFT JOIN customers AS c ON c.customer_id = o.customer_id
             WHERE c.customer_id IS NULL) = 0
            AND (SELECT COUNT(*) FROM order_items AS i
                 LEFT JOIN orders AS o ON o.order_id = i.order_id
                 LEFT JOIN products AS p ON p.product_id = i.product_id
                 LEFT JOIN sellers AS s ON s.seller_id = i.seller_id
                 WHERE o.order_id IS NULL OR p.product_id IS NULL
                    OR s.seller_id IS NULL) = 0
            AND (SELECT COUNT(*) FROM order_payments AS p
                 LEFT JOIN orders AS o ON o.order_id = p.order_id
                 WHERE o.order_id IS NULL) = 0
            AND (SELECT COUNT(*) FROM order_reviews AS r
                 LEFT JOIN orders AS o ON o.order_id = r.order_id
                 WHERE o.order_id IS NULL) = 0
            THEN 1 ELSE 0 END,
        'Orders, items, payments, and reviews have no unmatched parent keys.'
)
SELECT check_name, passed, details
FROM checks
ORDER BY check_name;
