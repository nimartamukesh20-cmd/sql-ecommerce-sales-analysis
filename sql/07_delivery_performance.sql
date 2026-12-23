-- Delivery-time metric: elapsed days from purchase to customer delivery.
-- Late means the actual delivery calendar date is after the estimated
-- delivery calendar date (delivery on the estimate date is not late).
-- Average and late rate use only delivered orders with purchase, actual and
-- estimated dates, and non-negative elapsed time. Excluded records are counted.
WITH delivered AS (
    SELECT
        order_id,
        order_purchase_timestamp,
        order_delivered_customer_date,
        order_estimated_delivery_date
    FROM orders
    WHERE order_status = 'delivered'
),
valid_delivery_dates AS (
    SELECT
        order_id,
        order_purchase_timestamp,
        order_delivered_customer_date,
        order_estimated_delivery_date,
        julianday(order_delivered_customer_date)
            - julianday(order_purchase_timestamp) AS delivery_days
    FROM delivered
    WHERE order_purchase_timestamp IS NOT NULL
      AND order_delivered_customer_date IS NOT NULL
      AND order_estimated_delivery_date IS NOT NULL
),
valid_deliveries AS (
    SELECT *
    FROM valid_delivery_dates
    WHERE delivery_days >= 0
)
SELECT
    (SELECT COUNT(*) FROM delivered) AS delivered_orders,
    (SELECT COUNT(*) FROM valid_deliveries) AS valid_delivery_records,
    (SELECT COUNT(*) FROM delivered
     WHERE order_delivered_customer_date IS NULL) AS missing_actual_delivery_dates,
    (SELECT COUNT(*) FROM delivered
     WHERE order_estimated_delivery_date IS NULL) AS missing_estimated_delivery_dates,
    (SELECT COUNT(*) FROM valid_delivery_dates
     WHERE delivery_days < 0) AS negative_delivery_duration_records,
    ROUND(AVG(delivery_days), 2) AS average_delivery_days,
    SUM(
        CASE
            WHEN date(order_delivered_customer_date)
                 <= date(order_estimated_delivery_date)
            THEN 1 ELSE 0
        END
    ) AS on_time_deliveries,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN date(order_delivered_customer_date)
                     <= date(order_estimated_delivery_date)
                THEN 1 ELSE 0
            END
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS on_time_delivery_percentage,
    SUM(
        CASE
            WHEN date(order_delivered_customer_date)
                 > date(order_estimated_delivery_date)
            THEN 1 ELSE 0
        END
    ) AS late_deliveries,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN date(order_delivered_customer_date)
                     > date(order_estimated_delivery_date)
                THEN 1 ELSE 0
            END
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS late_delivery_percentage
FROM valid_deliveries;
