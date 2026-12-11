CREATE OR REPLACE VIEW retail_sales AS
SELECT
    t.household_key,
    t.BASKET_ID,
    t.DAY,
    t.WEEK_NO,
    t.PRODUCT_ID,
    t.STORE_ID,
    t.QUANTITY,
    t.SALES_VALUE,
    t.RETAIL_DISC,
    t.COUPON_DISC,
    p.DEPARTMENT,
    p.COMMODITY_DESC,
    p.BRAND
FROM transaction_data AS t
LEFT JOIN product AS p
    ON t.PRODUCT_ID = p.PRODUCT_ID;
