import secrets
import string

from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.utils import timezone


ALPHABET = string.digits + string.ascii_lowercase + string.ascii_uppercase

def generate_code(length=None):
    length = length or settings.SHORT_CODE_LENGTH
    return ''.join(secrets.choice(ALPHABET) for _ in range(length))


class Shortlink(models.Model):
    '''
    This model stores the generated code for the original url and created at datetime.
    '''
    code = models.CharField(max_length=16, unique=True)
    original_url = models.URLField(max_length=2048)
    created_at = models.DateTimeField(auto_now_add=True)

    @classmethod
    def create_for(cls, url):
        for _ in range(5):
            try:
                with transaction.atomic():
                    return cls.objects.create(original_url=url, code=generate_code())
            except IntegrityError:
                continue
            raise RuntimeError('Cannot generate unique code.')

    def __str__(self):
        return f"{self.code} -- {self.original_url}"

class Click(models.Model):
    '''
    This model stores analytical information of shortlink url.
    '''
    shortlink = models.ForeignKey(Shortlink, on_delete=models.CASCADE, related_name='clicks')
    clicked_at = models.DateTimeField(default=timezone.now)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=512, blank=True)
    referrer = models.CharField(max_length=2048, blank=True)

    class Meta:
        indexes = [models.Index(fields=["shortlink", "clicked_at"], name="click_url_time_idx")]

