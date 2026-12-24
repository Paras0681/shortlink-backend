import json
import logging

import redis
from django.conf import settings

from . import redis_client
from .models import Shortlink

logger = logging.getLogger(__name__)

NEGATIVE = "__none__"

def _url_key(code):
    return f"url:{code}"

def _analytics_key(code):
    return f"analytics:{code}"

def _db_lookup(code):
    return Shortlink.objects.filter(code=code).values_list('original_url', flat=True).first()

def get_original_url(code):
    key = _url_key(code)
    try:
        r = redis_client.get_redis()
        cached = r.get(key)
    except redis.RedisError:
        logger.warning("Redis unavailable; reading %s from the database", code)
        return _db_lookup(code)
    if cached == NEGATIVE:
        return None
    if cached is not None:
        return cached

    url = _db_lookup(code)
    try:
        if url is None:
            r.setex(key, settings.NEGATIVE_CACHE_TTL, NEGATIVE)
        else:
            r.setex(key,settings.CACHE_TTL, url)
    except redis.RedisError:
        logger.warning("Redis unavailable; could not cache %s", code)
    return url

def cache_new_url(code, url):
    try:
        r = redis_client.get_redis()
        r.setex(
            _url_key(code),
            settings.CACHE_TTL,
            url
        )
    except redis.RedisError:
        logger.warning("Redis unavailable; could not warm cache for %s", code)


def get_cached_analytics(code):
    try:
        r = redis_client.get_redis()
        raw = r.get(_analytics_key(code))
    except redis.RedisError:
        return None
    return json.loads(raw) if raw else None

def set_cached_analytics(code, payload):
    try:
        r = redis_client.get_redis()
        r.setex(_analytics_key(code), settings.CACHE_TTL, json.dumps(payload))
    except redis.RedisError:
        logger.warning("Redis unavailable; could not cache analytics for %s", code)


def invalidate_analytics(codes):
    keys = [_analytics_key(c) for c in codes]
    if not keys:
        return
    try:
        r = redis_client.get_redis()
        r.delete(*keys)
    except redis.RedisError:
        logger.warning("Redis unavailable; analytics cache will expire by TTL")