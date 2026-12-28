-- Every price point belongs to a product.
SELECT price_points.id
FROM price_points
LEFT JOIN products ON price_points.product_id = products.id
WHERE products.id IS NULL
