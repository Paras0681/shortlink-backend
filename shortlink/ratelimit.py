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

