import time

import redis
from django.core.management.base import BaseCommand

from shortlink.clicks import flush_clicks


class Command(BaseCommand):
    help = "Move queued click event from Redis into the database."

    def add_arguments(self, parser):
        parser.add_argument(
            "--interval",
            type=int,
            default=0,
            help="Seconds between flushes. 0 (default) flushes once and exists.",
        )

    def handle(self, *args, **options):
        interval = options["interval"]
        while True:
            try: 
                written = flush_clicks()
                if written:
                    self.stdout.write(f"Flushed {written} clicks")
            except redis.RedisError as exc:
                self.stderr.write(f"Redis unavailable: {exc}")
            if interval <= 0:
                break
            time.sleep(interval)
