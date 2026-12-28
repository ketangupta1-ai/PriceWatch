-- Stored prices are above zero.
SELECT price_points.id
FROM price_points
WHERE price_points.price_cents <= 0
