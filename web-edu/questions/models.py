from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector
from django.db import models, transaction
from django.db.models import Sum
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.urls import reverse
from core.models import DefaultModel
from .managers import QuestionManager, AnswerManager


class Tag(models.Model):
    name = models.SlugField('Название тега', max_length=50, unique=True, allow_unicode=True)

    class Meta:
        verbose_name = 'Тег'
        verbose_name_plural = 'Теги'
        constraints = [models.CheckConstraint(condition=models.Q(name__regex=r'^[\w-]+$'), name='tag_name_slug')]

    def __str__(self):
        return self.name


class RatedModel(DefaultModel):
    rating = models.IntegerField('Рейтинг', default=0, editable=False)

    class Meta:
        abstract = True

    def recalculate_rating(self):
        self.rating = self.likes.aggregate(total=Sum('value'))['total'] or 0
        type(self).objects.filter(pk=self.pk).update(rating=self.rating)


class Question(RatedModel):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                               related_name='questions', verbose_name='Автор вопроса')
    title = models.CharField('Заголовок вопроса', max_length=150)
    text = models.CharField('Текст вопроса', max_length=4095)
    tags = models.ManyToManyField(Tag, related_name='questions', blank=True,
                                 verbose_name='Теги вопроса')
    objects = QuestionManager()

    class Meta:
        verbose_name = 'Вопрос'
        verbose_name_plural = 'Вопросы'
        indexes = [
            models.Index(fields=['-created_at', '-id'], name='question_newest_idx'),
            GinIndex(SearchVector('title', 'text', config='russian'), name='question_search_idx'),
            models.Index(fields=['-rating', '-id'], name='question_rating_idx'),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('questions:question', args=[self.pk])


class Answer(RatedModel):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                               related_name='answers', verbose_name='Автор ответа')
    question = models.ForeignKey(Question, on_delete=models.CASCADE,
                                 related_name='answers', verbose_name='Вопрос')
    text = models.CharField('Текст ответа', max_length=4095)
    is_correct = models.BooleanField('Правильный ответ', default=False)
    objects = AnswerManager()

    class Meta:
        verbose_name = 'Ответ'
        verbose_name_plural = 'Ответы'
        constraints = [models.UniqueConstraint(fields=['question'], condition=models.Q(is_correct=True),
                                               name='one_correct_answer_per_question')]
        indexes = [models.Index(fields=['question', '-rating', '-created_at', '-id'],
                                name='answer_question_rating_idx')]

    def __str__(self):
        return self.text[:50]


    def get_absolute_url(self):
        page = Answer.objects.page_for(self)
        return f'{self.question.get_absolute_url()}?page={page}#answer-{self.pk}'


class Vote(models.Model):
    class Meta:
        abstract = True

    @transaction.atomic
    def save(self, *args, **kwargs):
        field = self._meta.get_field(self.target_field)
        target_id = getattr(self, field.attname)
        ids = {target_id}
        if self.pk:
            old_id = type(self).objects.filter(pk=self.pk).values_list(field.attname, flat=True).first()
            if old_id is not None:
                ids.add(old_id)
        targets = list(field.related_model.objects.select_for_update().filter(pk__in=ids).order_by('pk'))
        super().save(*args, **kwargs)
        for target in targets:
            target.recalculate_rating()


class QuestionLike(Vote):
    target_field = 'question'
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name='question_likes', verbose_name='Пользователь')
    question = models.ForeignKey(Question, on_delete=models.CASCADE,
                                 related_name='likes', verbose_name='Вопрос')
    value = models.SmallIntegerField('Оценка', choices=[(1, 'Лайк'), (-1, 'Дизлайк')])

    class Meta:
        verbose_name = 'Оценка вопроса'
        verbose_name_plural = 'Оценки вопросов'
        constraints = [
            models.UniqueConstraint(fields=['user', 'question'], name='user_question_unique'),
            models.CheckConstraint(condition=models.Q(value__in=[-1, 1]), name='question_like_value_valid'),
        ]

    def __str__(self):
        return f'Пользователь {self.user_id}, вопрос {self.question_id}: {self.value}'


class AnswerLike(Vote):
    target_field = 'answer'
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name='answer_likes', verbose_name='Пользователь')
    answer = models.ForeignKey(Answer, on_delete=models.CASCADE,
                               related_name='likes', verbose_name='Ответ')
    value = models.SmallIntegerField('Оценка', choices=[(1, 'Лайк'), (-1, 'Дизлайк')])

    class Meta:
        verbose_name = 'Оценка ответа'
        verbose_name_plural = 'Оценки ответов'
        constraints = [
            models.UniqueConstraint(fields=['user', 'answer'], name='user_answer_unique'),
            models.CheckConstraint(condition=models.Q(value__in=[-1, 1]), name='answer_like_value_valid'),
        ]

    def __str__(self):
        return f'Пользователь {self.user_id}, ответ {self.answer_id}: {self.value}'


@receiver(post_delete, sender=QuestionLike)
@receiver(post_delete, sender=AnswerLike)
def recalculate_deleted_vote(sender, instance, **kwargs):
    field = instance._meta.get_field(instance.target_field)
    target = field.related_model.objects.select_for_update().filter(
        pk=getattr(instance, field.attname)).first()
    if target is not None:
        target.recalculate_rating()
