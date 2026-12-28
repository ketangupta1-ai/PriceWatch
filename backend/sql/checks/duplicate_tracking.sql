-- A user tracks each address once.
SELECT
    user_id,
    url
FROM products
GROUP BY user_id, url
HAVING COUNT(*) > 1
