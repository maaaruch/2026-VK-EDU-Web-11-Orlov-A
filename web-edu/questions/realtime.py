import time
import jwt
from django.conf import settings


def connection_token(user):
    return jwt.encode({'sub': str(user.pk) if user.is_authenticated else 'guest',
                       'exp': int(time.time()) + 3600}, settings.CENTRIFUGO_TOKEN_SECRET, algorithm='HS256')
