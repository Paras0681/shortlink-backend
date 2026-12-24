from unittest import mock

import fakeredis
from django.test import TestCase
from rest_framework.test import APIClient

from shortlink.models import Shortlink

class RedisTestCase(TestCase):
    def setUp(self):
        super().setUp()
        self.redis = fakeredis.FakeRedis(server=fakeredis.FakeServer(), decode_responses=True)
        patcher = mock.patch("shortlink.redis_client.get_redis", return_value=self.redis)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = APIClient()

    def make_code(self, url = "https://example.com/page"):
        return Shortlink.create_for(url)
