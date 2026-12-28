# API examples

Every changing request needs `X-Requested-With: price-tracker`. The session is a cookie, so keep a cookie file.

```bash
B=http://127.0.0.1:8000/api
H='X-Requested-With: price-tracker'
J='Content-Type: application/json'

# Create an account (password of 10 characters or more). Use /auth/login afterwards.
curl -c jar -H "$H" -H "$J" -d '{"email":"you@example.com","password":"a-long-password"}' $B/auth/register

# Track a product; selector and target are optional
curl -b jar -H "$H" -H "$J" -d '{"url":"https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html","target":"45"}' $B/products

curl -b jar $B/products                                  # list
curl -b jar -X POST -H "$H" $B/products/1/check          # check now
curl -b jar -X PATCH -H "$H" -H "$J" -d '{"target":"40"}' $B/products/1
curl -b jar -X DELETE -H "$H" $B/products/1
```

Interactive documentation is at `/api/docs` on a running server.
