-- Every product has at least one price point.
SELECT products.id
FROM products
LEFT JOIN price_points ON products.id = price_points.product_id
WHERE price_points.id IS NULL
