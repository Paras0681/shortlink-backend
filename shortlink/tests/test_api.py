from shortlink.models import Shortlink
from .base import RedisTestCase

class HealthTests(RedisTestCase):
    def test_health_ok(self):
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"status": "ok"})

class CreateTests(RedisTestCase):
    def test_create_shortlink_with_201(self):
        resp = self.client.post("/api/shortlink",  {"url": "https://www.djangoproject.com/"}, format="json")
        self.assertEqual(resp.status_code, 201)
        body = resp.json()
        self.assertEqual(body["original_url"], "https://www.djangoproject.com/")
        self.assertTrue(body["shortlink"].endswith("/" + body["code"]))
        self.assertEqual(len(body["code"]), 7)
        self.assertTrue(Shortlink.objects.filter(code=body["code"]).exists())

    def test_create_invalid_url_with_404(self):
        resp = self.client.post("/api/shortlink",  {"url": "hehehe"}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Shortlink.objects.count(), 0)

    def test_missing_url_rejected(self):
        resp = self.client.post("/api/shortlink", {}, format="json")
        self.assertEqual(resp.status_code, 400)


class RedirectTests(RedisTestCase):
    def test_redirects_with_302(self):
        obj = self.make_code("https://www.youtube.com/")
        resp = self.client.get(f"/{obj.code}")
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], "https://www.youtube.com/")

    def test_unknown_code(self):
        resp = self.client.get("doesnotexist")
        self.assertEqual(resp.status_code, 404)


class AnalyticsTests(RedisTestCase):
    def test_new_url_has_zero_clicks(self):
        obj = self.make_code()
        resp = self.client.get(f"/api/analytics/{obj.code}")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["total_clicks"], 0)
        self.assertEqual(body["clicks_per_day"], [])
        self.assertEqual(body["top_referrers"], [])