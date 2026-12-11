CREATE TABLE transaction_data (
    household_key INTEGER,
    basket_id INTEGER,
    product_id INTEGER,
    week_no INTEGER,
    sales_value NUMERIC
);

CREATE TABLE product (
    product_id INTEGER PRIMARY KEY,
    department TEXT,
    commodity_desc TEXT
);

CREATE VIEW retail_sales AS
SELECT t.household_key, t.basket_id, t.product_id, t.week_no,
       t.sales_value AS sales_value, p.department, p.commodity_desc
FROM transaction_data AS t
LEFT JOIN product AS p ON t.product_id = p.product_id;
