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