from django.db import models
from .pagination import ANSWER_PAGE_SIZE
from django.db.models import Count, OuterRef, Subquery, Q
from django.db.models.functions import Coalesce


def with_user_vote(queryset, user, model, relation):
    if not user.is_authenticated:
        return queryset
    votes = model.objects.filter(user=user, **{relation: OuterRef('pk')}).values('value')[:1]
    return queryset.annotate(vote=Coalesce(Subquery(votes), 0))


class QuestionManager(models.Manager):
    def for_display(self, with_counts=True):
        queryset = self.select_related('author', 'author__profile').prefetch_related('tags')
        if not with_counts:
            return queryset
        from .models import Answer
        counts = Answer.objects.filter(question_id=OuterRef('pk')).order_by().values('question_id').annotate(total=Count('id')).values('total')
        return queryset.annotate(
            answer_count=Coalesce(Subquery(counts), 0))

    def add_answer_counts(self, questions):
        from .models import Answer
        questions = list(questions)
        counts = dict(Answer.objects.filter(question_id__in=[q.pk for q in questions])
                      .values('question_id').annotate(total=Count('pk')).values_list('question_id', 'total'))
        for question in questions:
            question.answer_count = counts.get(question.pk, 0)
        return questions

    def search(self, text):
        import re
        from django.contrib.postgres.search import SearchVector, SearchQuery, SearchRank
        terms = re.findall(r'\w+', text, flags=re.UNICODE)
        if not terms:
            return self.none()
        query = SearchQuery(' & '.join(term + ':*' for term in terms), search_type='raw', config='russian')
        vector = SearchVector('title', 'text', config='russian')
        return self.annotate(search=vector).filter(search=query).annotate(
            rank=SearchRank(vector, query)).order_by('-rank', '-pk')

    def newest(self):
        return self.for_display(with_counts=False).order_by('-created_at', '-id')

    def popular(self):
        return self.for_display(with_counts=False).order_by('-rating', '-id')

    def by_tag(self, tag):
        return self.popular().filter(tags=tag)


class AnswerManager(models.Manager):
    def for_question(self, question):
        return self.select_related('author', 'author__profile').filter(
            question=question).order_by('-rating', '-created_at', '-id')

    def page_for(self, answer, per_page=ANSWER_PAGE_SIZE):
        before = self.filter(question_id=answer.question_id).filter(
            Q(rating__gt=answer.rating) |
            Q(rating=answer.rating, created_at__gt=answer.created_at) |
            Q(rating=answer.rating, created_at=answer.created_at, pk__gt=answer.pk))
        return before.count() // per_page + 1
