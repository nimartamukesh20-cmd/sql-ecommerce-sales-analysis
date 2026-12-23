-- Review-score distribution for reviews associated with delivered orders.
-- Each source review row is counted once. Repeated review_id values are
-- retained as separate records because the source contains duplicate IDs.
WITH delivered_order_reviews AS (
    SELECT r.review_score
    FROM order_reviews AS r
    INNER JOIN orders AS o ON o.order_id = r.order_id
    WHERE o.order_status = 'delivered'
),
score_counts AS (
    SELECT review_score, COUNT(*) AS review_rows
    FROM delivered_order_reviews
    GROUP BY review_score
)
SELECT
    review_score,
    review_rows,
    ROUND(
        100.0 * review_rows / NULLIF(SUM(review_rows) OVER (), 0),
        2
    ) AS review_share_pct
FROM score_counts
ORDER BY review_score;
