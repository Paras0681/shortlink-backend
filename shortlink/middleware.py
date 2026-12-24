import logging
import socket

import redis
from django.conf import settings
from django.http import JsonResponse

from . import ratelimit

logger = logging.getLogger(__name__)
INSTANCE_ID = socket.gethostname()


class InstanceHeaderMiddleware:
    """
    Adds X-Served-By so you can see which backend answered (required for load balancer).
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["X-Served-By"] = INSTANCE_ID
        return response

def _scope_for(request):
    path, method = request.path, request.method
    if path == "/api/health":
        return None
    if path == "/api/shortlink" and method == "POST":
        return "create"
    if path.startswith("/api/analytics") and method in ("GET", "HEAD"):
        return "analytics"
    if method in ("GET", "HEAD") and not path.startswith("/api"):
        return "redirect"
    return None


def _add_headers(response, result):
    response["X-Ratelimit-Limit"] = str(result.limit)
    response["X-Ratelimit-Remaining"] = str(result.remaining)


class RateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        scope = _scope_for(request) if settings.RATE_LIMIT_ENABLED else None
        result = None

        if scope:
            limit, window = settings.RATE_LIMITS[scope]
            ip = ratelimit.client_ip(request) or "unknown"
            try:
                result = ratelimit.hit(scope, ip, limit, window)
            except redis.RedisError:
                logger.warning("Rate limiter unavailable; allowing request")

            if result is not None and not result.allowed:
                response = JsonResponse({"detail": "Rate limit exceeded. Try again later."}, status=429)
                response["Retry-After"] = str(result.retry_after)
                _add_headers(response, result)
                return response

        response = self.get_response(request)
        if result is not None:
            _add_headers(response, result)
        return response
