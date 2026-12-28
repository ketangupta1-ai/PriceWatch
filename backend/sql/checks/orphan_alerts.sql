-- Every alert belongs to a product.
SELECT alerts.id
FROM alerts
LEFT JOIN products ON alerts.product_id = products.id
WHERE products.id IS NULL
