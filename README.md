## Summary:

**A url-shortener system built on Django+DRF, nginx load balancer, Redis and 
Redis-backed rate limiter along with a live dashboard for testing it.**
link: [Click here to open -](https://shortlink-url-generator.vercel.app/) https://shortlink-url-generator.vercel.app/

## Features:

- Shortlink API.
- Redis cache-aside lookups, short-lived negative caching for unknown codes.
- Per-IP rate limiting with `429` responses and `Retry-After` / rate-limit headers.
- Click tracking that never writes to the database on the redirect path.
- nginx round-robin load balancing across three gunicorn containers.
- Locust service for heavier load tests.

## Architecture:

![alt text](image.png)
```
Redis for URL cache, click queue, rate-limit counters.
PostgreSQL for links, clicks.
worker for (flush_clicks) drains the Redis click queue into PostgreSQL.
```

## How it works:

**Caching:** A redirect first looks for `url:<code>` in Redis. On a miss it queries PostgreSQL and stores the result with a TTL. Unknown codes are cached for a short time as a negative entry, so scans of random codes do not reach the database. If Redis is unreachable, lookups fall back to PostgreSQL.

**Click tracking:** A redirect pushes a small JSON event onto a Redis list instead of writing to the database. The `worker` drains the list in batches and bulk-inserts the rows. Analytics are therefore eventually consistent: they lag by up to the flush interval plus the analytics cache TTL.

**Rate limiting:** Middleware applies a sliding-window counter per client IP and scope (`create`, `redirect`, `analytics`). Over the limit, the API returns `429` with `Retry-After`. The counters live in Redis, so the limit is shared by all three app containers. If Redis is unavailable the limiter fails open and logs a warning, so an outage does not take the service down.

**Client IP:** Behind nginx every connection comes from the nginx container, so the app reads the client address from `X-Forwarded-For`. nginx appends the address it saw, and the app trusts only the rightmost entry (`TRUST_PROXY_HEADERS=1`), because earlier entries can be forged by the client.

## API endpoints:

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/shortlink` | Create a short link. body: `{"url": "https://..."}` |
| `GET` | `/<code>` | 302 redirect to the original URL |
| `GET` | `/api/analytics/<code>` | Total clicks, clicks per day, top referrers |
| `GET` | `/api/health` | Liveness check (not rate limited) |

```bash
# create
curl -X POST https://localhost/api/shortlink \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.djangoproject.com/"}'
# {"code":"ZssFHGw","shortlink":"http://localhost/ZssFHGw","original_url":"https://www.djangoproject.com/"}

# follow it
curl -i https://localhost/ZssFHGw

# analytics (click counts appear after the next worker flush)
curl https://localhost/api/analytics/ZssFHGw
```

## Run it locally:

Requires Docker and Docker Compose.

```bash
git clone https://github.com/Paras0681/shortlink-backend.git
cd shortlink-backend
touch .env # create .env file and set SECRET_KEY and the database password and all the required variables
nano .env # Ctrl + o, Enter and Ctrl + X
cat .env # verify the data
docker compose up --build
```

![alt text](image-4.png)

API is at `http://localhost:8080/api`. Check the load balancing:

```wsl
for i in $(seq 1 6); do     echo "Request $i";     curl -s -o /dev/null -D - http://localhost:8080/api/health | grep -i x-upstream; done
```
![alt text](image-5.png)

You should see the three backend addresses rotating.

Run the unit tests (they use an in-memory fake Redis, so no server is needed):

```bash
docker compose exec web1 python manage.py test
```

## Load API testing:

The dashboard's **Load test** tab sends requests from the browser against the live API and charts the responses, including `429`s from the rate limiter. 

For heavier tests, use the Locust service:

```bash
docker compose --profile loadtest up -d locust
# open the Locust UI and set the Host field to exactly: http://nginx
```

The Host must be `http://nginx` (no trailing slash): Locust runs inside the Docker network, where the public IP and `localhost` do not reach nginx.

To test throughput without hitting the limiter, raise the limits instead of disabling it, for example `RATE_LIMIT_CREATE_PER_MIN=1000`, so `429`s still show up in the results.

### Real Measured results on a VM (one run, small VM):

![alt text](image-1.png)

A single 100-user run against nginx on the project's Oracle VM (about 1 GB of RAM), 
**with the rate limiter disabled**:

That is about 125 requests per second with no failures. It is one short run with 100 users, so it shows steady-state latency on small hardware, not the service's capacity limit. The first request to each backend after an idle period can take a second or more on this VM.

| Endpoint | Requests | Median | 95th percentile |
|---|---|---|---|
| `GET /<code>` | 3314 | 510 ms | 710 ms |
| `GET /api/analytics/<code>` | 624 | 510 ms | 720 ms |
| `POST /api/shortlink` | 439 | 500 ms | 710 ms |
| Aggregated | 4377 | 510 ms | 710 ms |
