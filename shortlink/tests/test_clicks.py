from io import StringIO

from django.core.management import call_command
from django.utils import timezone

from shortlink import clicks
from shortlink.models import Click

from .base import RedisTestCase

class ClickQueueTests(RedisTestCase):
    def test_redirect_queues_instead_of_db(self):
        obj = self.make_code()
        self.client.get(f"/{obj.code}")
        self.client.get(f"/{obj.code}")
        self.assertEqual(Click.objects.count(), 0)
        self.assertEqual(self.redis.llen("clicks:queue"), 2)

    def test_flush_row_writes_and_empty_queue(self):
        obj = self.make_code()
        self.client.get(
            f"/{obj.code}", 
            HTTP_USER_AGENT="TestAgent/1.0", 
            HTTP_REFERER="https://www.youtube.com/", 
            REMOTE_ADDR="203.0.113.9"
        )
        self.client.get(f"/{obj.code}")
        self.assertEqual(clicks.flush_clicks(), 2)
        self.assertEqual(Click.objects.filter(shortlink=obj).count(), 2)
        self.assertEqual(self.redis.llen("clicks:queue"), 0)
        row = Click.objects.filter(referrer="https://www.youtube.com/").get()
        self.assertEqual(row.user_agent, "TestAgent/1.0")
        self.assertEqual(row.ip_address, "203.0.113.9")


class AnalyticsAfterFlushTests(RedisTestCase):
    def test_counts_days_and_referrers(self):
        obj = self.make_code()
        for ref in ["https://www.youtube.com/", "https://www.youtube.com/", "https://b.example/"]:
            clicks.record_click(obj.code, "198.51.100.1", "ua", ref)
        clicks.flush_clicks()

        body = self.client.get(f"/api/analytics/{obj.code}").json()
        self.assertEqual(body["total_clicks"], 3)
        self.assertEqual(body["clicks_per_day"], [{"date": timezone.now().date().isoformat(), "count": 3}])
        self.assertEqual(body["top_referrers"][0], {"referrer": "https://www.youtube.com/", "count": 2})

    def test_analytics_response_is_cached(self):
        obj = self.make_code()
        self.client.get(f"/api/analytics/{obj.code}")
        self.assertGreater(self.redis.ttl(f"analytics:{obj.code}"), 0)
        with self.assertNumQueries(0):
            self.client.get(f"/api/analytics/{obj.code}")