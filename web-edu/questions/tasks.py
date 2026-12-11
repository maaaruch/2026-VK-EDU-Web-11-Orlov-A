import requests
from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from .models import Answer
from .sidebar import refresh, popular_tags, best_members


@shared_task
def refresh_popular_tags():
    refresh('sidebar:tags', popular_tags)


@shared_task
def refresh_best_members():
    refresh('sidebar:members', best_members)


@shared_task(autoretry_for=(requests.RequestException, RuntimeError), retry_backoff=True, max_retries=3)
def publish_answer(answer_id):
    answer = Answer.objects.filter(pk=answer_id).first()
    if answer is None:
        return
    response = requests.post(settings.CENTRIFUGO_API_URL,
        headers={'X-API-Key': settings.CENTRIFUGO_API_KEY},
        json={'channel': f'questions:{answer.question_id}', 'data': {'answer_id': answer.pk},
              'idempotency_key': f'answer-{answer.pk}'}, timeout=10)
    response.raise_for_status()
    if response.json().get('error'):
        raise RuntimeError('Centrifugo rejected publication')


@shared_task(autoretry_for=(OSError,), retry_backoff=True, max_retries=3)
def notify_question_author(answer_id):
    answer = Answer.objects.select_related('question__author', 'author').filter(pk=answer_id).first()
    if answer is None or not answer.question.author.email:
        return
    send_mail(f'Новый ответ: {answer.question.title}',
              f'{answer.author.get_full_name() or answer.author.username} ответил на ваш вопрос.\n\n'
              f'{answer.text}\n\n{settings.SITE_URL}{answer.get_absolute_url()}',
              settings.DEFAULT_FROM_EMAIL, [answer.question.author.email])
