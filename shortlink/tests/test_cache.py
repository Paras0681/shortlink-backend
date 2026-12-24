from unittest import mock

import redis
from django.conf import settings

from shortlink.models import Click

from .base import RedisTestCase


class RedirectCacheTests(RedisTestCase):
    def test_miss_then_hit(self):
        obj = self.make_code("https://www.youtube.com/")
        with self.assertNumQueries(1):
            self.assertEqual(self.client.get(f"/{obj.code}").status_code, 302)
        with self.assertNumQueries(0):
            resp = self.client.get(f"/{obj.code}")
            self.assertEqual(resp["Location"], "https://www.youtube.com/")

    def test_cache_entry_has_ttl(self):
        obj=self.make_code()
        self.client.get(f"/{obj.code}")
        ttl = self.redis.ttl(f"url:{obj.code}")
        self.assertGreater(ttl, 0)
        self.assertLessEqual(ttl, settings.CACHE_TTL)

    def test_unknown_code_negatively_cached(self):
        with self.assertNumQueries(1):
            self.assertEqual(self.client.get("/missing1").status_code, 404)
        with self.assertNumQueries(0):
            self.assertEqual(self.client.get("/missing1").status_code, 404)
        self.assertEqual(self.redis.get("url:missing1"), "__none__")
        self.assertLessEqual(self.redis.ttl("url:missing1"), settings.NEGATIVE_CACHE_TTL)

    def test_create_warm_cache_redirect(self):
        resp = self.client.post("/api/shortlink", {"url": "https://www.youtube.com/"}, format="json")
        code = resp.json()["code"]
        self.assertEqual(self.redis.get(f"url:{code}"),  "https://www.youtube.com/")
        with self.assertNumQueries(0):
            self.assertEqual(self.client.get(f"/{code}").status_code, 302)

    def test_redirect_with_redis_down(self):
        obj = self.make_code( "https://www.youtube.com/")
        with mock.patch("shortlink.redis_client.get_redis", side_effect=redis.ConnectionError("down")):
            resp = self.client.get(f"/{obj.code}")
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], "https://www.youtube.com/")
        self.assertEqual(Click.objects.filter(shortlink=obj).count(), 1)
