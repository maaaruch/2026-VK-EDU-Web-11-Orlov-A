from django.db import models
from django.db.models import Count, OuterRef, Subquery
from django.db.models.functions import Coalesce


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
