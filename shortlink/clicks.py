import ipaddress
import json
import logging

import redis
from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from . import cache, redis_client
from .models import Click, Shortlink

logger = logging.getLogger(__name__)


def clean_ip(value):
    try:
        return str(ipaddress.ip_address((value or "").strip()))
    except ValueError:
        return None

def record_click(code, ip, user_agent, referrer):
    event = {
        "code": code,
        "ip": clean_ip(ip),
        "ua": user_agent,
        "ref": referrer,
        "ts": timezone.now().isoformat(),
    }
    try:
        redis_client.get_redis().lpush(settings.CLICK_QUEUE_KEY, json.dumps(event))
    except redis.RedisError:
        logger.warning("Redis unavailable; writing click for %s directly to the database", code)
        _write_events([event])

def _write_events(events):
    codes = {e["code"] for e in events}
    ids = dict(Shortlink.objects.filter(code__in=codes).values_list("code", "id"))
    rows = [
        Click(
            shortlink_id=ids[e["code"]],
            ip_address=e["ip"],
            user_agent=e["ua"],
            referrer=e["ref"],
            clicked_at=parse_datetime(e["ts"]),
        )
        for e in events
        if e["code"] in ids
    ]
    Click.objects.bulk_create(rows)
    cache.invalidate_analytics(codes)
    return len(rows)


def flush_clicks(batch_size=None):
    batch = batch_size or settings.CLICK_FLUSH_BATCH
    key = settings.CLICK_QUEUE_KEY
    r = redis_client.get_redis()
    written = 0
    while True:
        pipe = r.pipeline(transaction=True)
        pipe.lrange(key, -batch, -1)
        pipe.ltrim(key, 0, -batch - 1)
        raw, _ = pipe.execute()
        if not raw:
            break
        written += _write_events([json.loads(item) for item in raw])
        if len(raw) < batch:
            break
    return written