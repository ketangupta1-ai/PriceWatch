-- The current price matches the newest history point (in-stock products).
WITH ranked AS (
    SELECT
        product_id,
        price_cents,
        ROW_NUMBER() OVER (
            PARTITION BY product_id
            ORDER BY checked_at DESC, id DESC
        ) AS newest
    FROM price_points
)

SELECT products.id
FROM products
INNER JOIN ranked ON products.id = ranked.product_id
WHERE
    ranked.newest = 1
    AND NOT products.out_of_stock
    AND products.last_price_cents <> ranked.price_cents
