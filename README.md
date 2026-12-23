# SQL E-Commerce Sales Analysis

A portfolio project analyzing Olist's Brazilian e-commerce order data with SQLite and SQL. The project builds a relational database, answers business questions with documented SQL, exports reusable result tables, and presents the findings in Python-generated charts.

## Project overview

The goal is to demonstrate an end-to-end analytics workflow: load and validate source data, define business metrics, query sales and customer behavior in SQL, and communicate the results clearly. The analysis focuses on completed orders, product and regional performance, payment preferences, customer retention, delivery reliability, reviews, and seller sales.

## Dataset and attribution

Source: [Brazilian E-Commerce Public Dataset by Olist on Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), published by **Olist**. Kaggle describes it as roughly 100,000 anonymized orders from 2016–2018, with order, item, payment, customer, seller, product, delivery, location, and review information. The original source includes nine CSV files used by this project.

Please retain attribution to Olist and follow the dataset's [CC BY-NC-SA 4.0 license](https://creativecommons.org/licenses/by-nc-sa/4.0/). The raw CSVs are not included in this repository; download them from Kaggle and place them in `data/` to reproduce the project.

## Technologies

- **SQL** for business analysis and validation
- **SQLite** for the relational database
- **Python** for data import, query execution, and chart generation
- **Pandas** for reading SQL-exported results
- **Matplotlib** for high-resolution charts

## Database structure

`ecommerce.db` contains nine tables:

| Table | Rows | Role |
|---|---:|---|
| `customers` | 99,441 | Customer records and `customer_unique_id` |
| `orders` | 99,441 | Order status, customer, and timestamps |
| `order_items` | 112,650 | Products, sellers, prices, and freight by order item |
| `order_payments` | 103,886 | Payment methods and sequences per order |
| `order_reviews` | 99,224 | Review scores and comments |
| `products` | 32,951 | Product details and category |
| `sellers` | 3,095 | Seller details and location |
| `product_category_translation` | 71 | Portuguese-to-English category lookup |
| `geolocation` | 1,000,163 | ZIP-prefix coordinates and place names |

**Relationships:** `customers` 1→many `orders`; `orders` 1→many `order_items`, `order_payments`, and `order_reviews`; `products` and `sellers` each 1→many `order_items`. `order_items` and `order_payments` use composite primary keys. `order_reviews` has a generated row key because the source repeats some `review_id` values. `geolocation` has a generated row key because ZIP prefixes repeat; it is not joined as a unique lookup. The category translation is a partial lookup, so it is not enforced as a foreign key.

The SQL first aggregates order items where needed to prevent fan-out when joining one-to-many tables.

## Business questions

The SQL queries in [`sql/`](sql/) answer:

1. How many delivered orders, how much merchandise sales, how many unique customers, and what average order value?
2. How do monthly merchandise sales and delivered-order volumes change?
3. Which 10 product categories have the highest merchandise sales?
4. Which customer states and cities generate the most merchandise sales?
5. Which payment methods are most frequently used?
6. What share of customers make repeat purchases?
7. What is the average delivery time, and what share of orders arrive late?
8. How are review scores distributed?
9. Which sellers have the highest merchandise sales?

## Key findings

All amounts below are **Brazilian reais (BRL)** and use delivered orders for completed-sales metrics.

- **Overall:** 96,478 delivered orders generated **R$ 13,221,498.11** in merchandise sales. There were 93,358 unique customers; average merchandise order value was **R$ 137.04**.
- **Monthly trend:** The highest complete month was November 2017, with 7,289 delivered orders and **R$ 987,765.37** in merchandise sales. The chart covers October 2016–July 2018, excludes partial boundary months, and includes zero-activity months.
- **Categories:** Health & Beauty led with **R$ 1,233,131.72**, followed by Watches & Gifts (**R$ 1,166,176.98**) and Bed, Bath & Table (**R$ 1,023,434.76**).
- **Customer geography:** São Paulo state led with **R$ 5,067,633.16**. São Paulo city was the top city, with **R$ 1,859,556.83**.
- **Payments:** Credit card accounted for 74.03% of payment records (74,586 records); boleto accounted for 19.05% (19,191 records). This is payment-record frequency, not a share of sales value.
- **Repeat purchases:** 2,801 of 93,358 customers with delivered orders purchased more than once: **3.00%**.
- **Delivery:** Average purchase-to-delivery time was **12.56 days**. Of 96,470 valid delivery records, 93.23% were on time and 6.77% were late.
- **Reviews:** Five-star reviews made up 59.22% of delivered-order review records; one-star reviews made up 9.76%.
- **Sellers:** Seller `4869f7a5dfa277a7dca6462dcf3b52b2` (Guariba, SP) led with **R$ 226,987.93** in merchandise sales from delivered orders.

## Visualizations

Charts are generated from the SQL result CSVs in `results/`, not by recalculating the business metrics in the plotting script.

| Monthly sales | Top categories |
|---|---|
| ![Monthly merchandise sales trend](visualizations/monthly_merchandise_sales.png) | ![Top 10 product categories by sales](visualizations/top_10_product_categories.png) |

| Top customer states | Payment methods |
|---|---|
| ![Top 10 customer states by sales](visualizations/top_10_customer_states.png) | ![Payment method distribution](visualizations/payment_method_distribution.png) |

| Review scores | Delivery performance |
|---|---|
| ![Customer review score distribution](visualizations/review_score_distribution.png) | ![On-time versus late delivery](visualizations/on_time_vs_late_delivery.png) |

| One-time and repeat customers |
|---|
| ![One-time versus repeat customer distribution](visualizations/one_time_vs_repeat_customers.png) |

## Business recommendations

- **Prioritize proven demand:** Review inventory and merchandising plans for Health & Beauty, Watches & Gifts, and Bed, Bath & Table. Validate profitability and stock constraints before expanding spend; sales alone do not measure margin.
- **Focus regional planning:** São Paulo, Rio de Janeiro, and Minas Gerais are the largest state markets. Use regional demand to guide controlled fulfillment and marketing tests.
- **Improve retention:** The 3.00% repeat-customer rate suggests testing post-purchase engagement or loyalty offers. Track repeat behavior over time before attributing changes to a campaign.
- **Investigate delivery exceptions:** Review late deliveries by carrier, region, and seller to identify operational bottlenecks; 6.77% of valid deliveries arrived after the estimated calendar date.
- **Protect checkout options:** Credit cards dominate payment records, while boleto is also material. Maintain a reliable card experience while monitoring conversion across payment methods.
- **Learn from reviews:** Investigate the themes behind one-star reviews and compare them with delivery and product experience before prioritizing service improvements.

## Metric definitions and limitations

- **Completed orders:** `orders.order_status = 'delivered'`.
- **Merchandise sales:** Sum of `order_items.price`; excludes freight (`freight_value`) and payment values. **Average order value** is this merchandise sales total divided by delivered orders.
- **Customers and repeat rate:** Individuals are identified by `customer_unique_id`. Repeat means at least two delivered orders in the observed dataset. The customer chart calls exactly-one-order customers “one-time”; this is not a first-ever acquisition cohort.
- **Monthly sales:** Grouped by purchase month. The first and last partial delivered-order months are excluded; full months with no delivered orders are shown as zero.
- **Payment distribution:** Share of payment rows among delivered orders, not distinct orders or revenue. An order can have multiple payment rows.
- **Delivery:** Duration is purchase timestamp to actual customer-delivery timestamp. Late means actual delivery calendar date is after the estimated calendar date; on-time includes delivery on the estimated date. Rates use the 96,470 records with required dates and non-negative duration; 8 delivered orders have no actual delivery date.
- **Reviews:** Each source review row is counted once. The source has 814 repeated `review_id` occurrences across 789 repeated IDs; rows are retained using a generated primary key.
- **Categories:** Two source categories lack English translations; the query falls back to the original category name. Some products have missing category and descriptive/dimension fields; blank CSV values are imported as SQL `NULL`.
- **Scope:** This is historical, anonymized marketplace data, not a current or complete view of Olist's business. Results describe the records and definitions above and should not be interpreted as causal or margin analysis.

## Reproduce the project

1. Download the [Olist dataset from Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and extract its nine CSV files into `data/`. The source data is ignored by Git.
2. Create and activate a Python environment, then install chart dependencies:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

3. Build the SQLite database. This rebuilds the target database; use a different `--db` path if you need to preserve an existing one.

   ```powershell
   python import_data.py
   ```

   The importer defaults to `data/` and `ecommerce.db`. It also accepts `--data-dir` and `--db`.

4. Execute the nine analysis queries and SQL validation checks; CSV outputs are written to `results/`.

   ```powershell
   python run_analysis.py
   ```

5. Generate the seven 300-DPI PNG charts from those CSV results:

   ```powershell
   python generate_visualizations.py
   ```

   Charts are written to `visualizations/`. Both scripts support custom paths with `--help`.

## Project structure

```text
.
├── data/                         # Local Kaggle CSVs; ignored by Git
├── ecommerce.db                  # Generated SQLite database; ignored by Git
├── import_data.py                # CSV-to-SQLite importer
├── sql/                          # Nine business queries and SQL validation
├── run_analysis.py               # Executes SQL and exports result CSVs
├── results/                      # Analysis CSVs and validation report
├── generate_visualizations.py    # Builds charts from results/
├── visualizations/               # Seven generated PNG charts
├── requirements.txt
└── README.md
```

`.gitignore` excludes raw data, generated database files, virtual environments, local editor settings, and common credential files.

## AI assistance

AI tools assisted with drafting and implementation of parts of the SQL and Python workflow. The import, analysis, validation, and visualization scripts were executed locally against the supplied dataset; the reported metrics and charts were checked against the exported SQL results.
