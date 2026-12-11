from calendar import monthrange
from datetime import timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models import Count, OuterRef, Subquery, Sum, IntegerField
from django.db.models.functions import Coalesce
from django.utils import timezone
from .models import Tag, Question, Answer


def popular_tags():
    now = timezone.now()
    month_index = now.year * 12 + now.month - 1 - 3
    year, month = divmod(month_index, 12)
    month += 1
    start = now.replace(year=year, month=month, day=min(now.day, monthrange(year, month)[1]))
    return list(Tag.objects.filter(questions__created_at__gte=start, questions__created_at__lte=now)
                .annotate(total=Count('questions')).order_by('-total', 'pk').values('name', 'total')[:10])


def best_members():
    now = timezone.now()
    start = now - timedelta(days=7)

    def scores(model):
        return (model.objects.filter(
            author_id=OuterRef('pk'), created_at__gte=start, created_at__lte=now,
        ).order_by().values('author_id').annotate(total=Sum('rating')).values('total'))

    users = get_user_model().objects.annotate(
        question_score=Subquery(scores(Question), output_field=IntegerField()),
        answer_score=Subquery(scores(Answer), output_field=IntegerField()),
    ).exclude(question_score__isnull=True, answer_score__isnull=True).annotate(
        score=Coalesce('question_score', 0) + Coalesce('answer_score', 0)
    ).order_by('-score', 'pk')[:10]
    return [{'username': u.username, 'name': u.get_full_name() or u.username, 'score': u.score} for u in users]


def refresh(key, loader):
    value = loader()
    cache.set(key, value, settings.SIDEBAR_CACHE_SECONDS)
    return value


def cached(key, loader):
    value = cache.get(key)
    return refresh(key, loader) if value is None else value
