from unittest import mock

import redis
from django.test import override_settings

from .base import RedisTestCase

LIMITS = {"create": (3, 60), "redirect": (3, 60), "analytics": (3, 60)}

@override_settings(RATE_LIMITS=LIMITS)
class RateLimitTests(RedisTestCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch("shortlink.ratelimit._now", return_value=6000.0)
        self.clock = patcher.start()
        self.addCleanup(patcher.stop)

    def post(self, ip="10.0.0.1", **extra):
        return self.client.post("/api/shortlink", {"url": "https://www.youtube.com/"}, format="json", REMOTE_ADDR=ip, **extra)

    def test_blocks_after_limit_with_429(self):
        for _ in range(3):
            self.assertEqual(self.post().status_code, 201)
        resp = self.post()
        self.assertEqual(resp.status_code, 429)
        self.assertEqual(resp["Retry-After"], "60")
        self.assertEqual(resp["X-RateLimit-Remaining"], "0")

    def test_allowed_responses_carry_limit_headers(self):
        resp = self.post()
        self.assertEqual(resp["X-RateLimit-Limit"], "3")
        self.assertEqual(resp["X-RateLimit-Remaining"], "2")

    def test_limits_are_per_ip(self):
        for _ in range(4):
            self.post(ip="10.0.0.1")
        self.assertEqual(self.post(ip="10.0.0.1").status_code, 429)
        self.assertEqual(self.post(ip="10.0.0.2").status_code, 201)

    def test_window_resets(self):
        for _ in range(4):
            self.post()
        self.assertEqual(self.post().status_code, 429)
        self.clock.return_value = 6000.0 + 120  # two windows later
        self.assertEqual(self.post().status_code, 201)
