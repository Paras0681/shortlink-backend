import ipaddress
import math
import time
from dataclasses import dataclass

from django.conf import settings

from . import redis_client


@dataclass
class RateResult:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int


def _now():
    return time.time()


def client_ip(request):
    if settings.TRUST_PROXY_HEADERS:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            candidate = forwarded.split(",")[-1].strip()
            try:
                return str(ipaddress.ip_address(candidate))
            except ValueError:
                pass
    return request.META.get("REMOTE_ADDR")

def hit(scope, ip, limit, window):
    now = _now()
    window_id = int(now//window)
    elapsed_fraction = ( now % window ) / window
    current_key = f"rl:{scope}:{ip}:{window_id}"
    previous_key = f"rl:{scope}:{ip}:{window_id - 1}"

    pipe = redis_client.get_redis().pipeline(transaction=True)
    pipe.incr(current_key)
    pipe.expire(current_key,window*2)
    pipe.get(previous_key)
    count, _, previous_raw = pipe.execute()

    estimate = count + int(previous_raw or 0) * (1 - elapsed_fraction)
    return RateResult(
        allowed=estimate<=limit,
        limit=limit,
        remaining=max(0, int(limit - estimate)),
        retry_after=max(1, math.ceil(window-(now%window))),
    )
