import random

from locust import HttpUser, between, task


class ShortenerUser(HttpUser):
    wait_time = between(0.05, 0.3)

    def on_start(self):
        self.codes = []
        self._create()

    def _create(self):
        with self.client.post(
            "/api/shortlink",
            json={"url": f"https://example.com/page/{random.randint(1, 10**9)}"},
            name="POST /api/shortlink",
            catch_response=True,
        ) as resp:
            if resp.status_code == 201:
                self.codes.append(resp.json()["code"])
                resp.success()
            elif resp.status_code == 429:
                resp.failure("429 rate limited")
            else:
                resp.failure(f"unexpected {resp.status_code} url={resp.url} server={resp.headers.get('Server')} body={resp.text[:100]!r}")

    @task(1)
    def create(self):
        self._create()

    @task(10)
    def redirect(self):
        if not self.codes:
            return
        with self.client.get(
            f"/{random.choice(self.codes)}", allow_redirects=False, name="GET /<code>", catch_response=True
        ) as resp:
            if resp.status_code == 302:
                resp.success()
            elif resp.status_code == 429:
                resp.failure("429 rate limited")
            else:
                resp.failure(f"unexpected {resp.status_code} url={resp.url} server={resp.headers.get('Server')} body={resp.text[:100]!r}")


    @task(2)
    def analytics(self):
        if not self.codes:
            return
        with self.client.get(
            f"/api/analytics/{random.choice(self.codes)}", name="GET /api/analytics/<code>", catch_response=True
        ) as resp:
            if resp.status_code == 200:
                resp.success()
            elif resp.status_code == 429:
                resp.failure("429 rate limited")
            else:
                resp.failure(f"unexpected {resp.status_code} url={resp.url} server={resp.headers.get('Server')} body={resp.text[:100]!r}")

