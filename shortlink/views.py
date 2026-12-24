from django.db.models import Count
from django.db.models.functions import TruncDate
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_safe
from rest_framework import serializers, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import cache, clicks
from .models import Shortlink
from .ratelimit import client_ip

class ShortlinkSerialier(serializers.Serializer):
    url = serializers.URLField(max_length=2048)

@api_view(['GET'])
@require_safe
def health(request):
    return Response({'status': 'ok'}, status=status.HTTP_200_OK)

@api_view(['POST'])
def create_shortlink(request):
    serializer = ShortlinkSerialier(data = request.data)
    serializer.is_valid(raise_exception=True)

    obj = Shortlink.create_for(url=serializer.validated_data['url'])
    cache.cache_new_url(obj.code, obj.original_url)
    return Response(
        {
        'code': obj.code,
        'shortlink': request.build_absolute_uri(f"/{obj.code}"),
        'original_url': obj.original_url    
        },
        status=status.HTTP_201_CREATED
    )

@api_view(['GET'])
@require_safe
def redirect_to_original(request, code):
    url = cache.get_original_url(code)
    if url is None:
        return Response({'detail': 'not found'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        pass
        clicks.record_click(
            code,
            client_ip(request),
            request.META.get("HTTP_USER_AGENT", ""),
            request.META.get("HTTP_REFERER", ""),
        )
    return HttpResponseRedirect(url)

def _build_analytics(obj):
    qs = obj.clicks
    daily = (
        qs.annotate(date=TruncDate("clicked_at"))
        .values("date")
        .annotate(count=Count("id"))
        .order_by("date")
    )
    top_referrers = (
        qs.exclude(referrer="")
        .values("referrer")
        .annotate(count=Count("id"))
        .order_by("-count")[:5]
    )
    return {
        "code": obj.code,
        "original_url": obj.original_url,
        "created_at": obj.created_at.isoformat(),
        "total_clicks": qs.count(),
        "clicks_per_day": [{"date": row["date"].isoformat(), "count": row["count"]} for row in daily],
        "top_referrers": list(top_referrers),
    }


@api_view(["GET"])
def analytics(request, code):
    payload = cache.get_cached_analytics(code)
    if payload is None:
        obj = get_object_or_404(Shortlink, code=code)
        payload = _build_analytics(obj)
        cache.set_cached_analytics(code, payload)
    return Response(payload)