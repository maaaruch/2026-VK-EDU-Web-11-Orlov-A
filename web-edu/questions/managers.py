from django.db import models
from django.db.models import Count, OuterRef, Subquery, Q
from django.db.models.functions import Coalesce


def with_user_vote(queryset, user, model, relation):
    if not user.is_authenticated:
        return queryset
    votes = model.objects.filter(user=user, **{relation: OuterRef('pk')}).values('value')[:1]
    return queryset.annotate(vote=Coalesce(Subquery(votes), 0))


class QuestionManager(models.Manager):
    def for_display(self):
        from .models import Answer
        counts = Answer.objects.filter(question_id=OuterRef('pk')).order_by().values('question_id').annotate(total=Count('id')).values('total')
        return self.select_related('author', 'author__profile').prefetch_related('tags').annotate(
            answer_count=Coalesce(Subquery(counts), 0))

    def newest(self):
        return self.for_display().order_by('-created_at', '-id')

    def popular(self):
        return self.for_display().order_by('-rating', '-id')

    def by_tag(self, tag):
        return self.popular().filter(tags=tag)


class AnswerManager(models.Manager):
    def for_question(self, question):
        return self.select_related('author', 'author__profile').filter(
            question=question).order_by('-rating', '-created_at', '-id')

    def page_for(self, answer, per_page=10):
        before = self.filter(question_id=answer.question_id).filter(
            Q(rating__gt=answer.rating) |
            Q(rating=answer.rating, created_at__gt=answer.created_at) |
            Q(rating=answer.rating, created_at=answer.created_at, pk__gt=answer.pk))
        return before.count() // per_page + 1
