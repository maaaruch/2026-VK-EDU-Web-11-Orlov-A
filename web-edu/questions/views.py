from django.conf import settings
from django.urls import reverse
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from .realtime import connection_token
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse
from core.decorators import ajax_post
from django.shortcuts import get_object_or_404, render, redirect
from .models import Question, Answer, Tag, QuestionLike, AnswerLike
from .pagination import paginate, QUESTION_PAGE_SIZE, ANSWER_PAGE_SIZE
from .forms import QuestionForm, AnswerForm, VoteForm, CorrectAnswerForm
from .managers import with_user_vote


def question_list(request, queryset, template, **context):
    page_obj = paginate(with_user_vote(queryset, request.user, QuestionLike, "question_id"), request, QUESTION_PAGE_SIZE)
    page_obj.object_list = Question.objects.add_answer_counts(page_obj.object_list)
    return render(request, template, {
        'questions': page_obj.object_list, 'page_obj': page_obj, **context,
    })


def index(request):
    return question_list(request, Question.objects.newest(), 'questions/index.html')


def hot(request):
    return question_list(request, Question.objects.popular(), 'questions/hot.html')


def tag(request, tag):
    tag = get_object_or_404(Tag, name=tag)
    return question_list(request, Question.objects.by_tag(tag), 'questions/tag.html', tag=tag)


def question(request, question_id):
    question = get_object_or_404(with_user_vote(Question.objects.for_display(), request.user,
                                               QuestionLike, 'question_id'), pk=question_id)
    if request.method == 'POST' and not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    form = AnswerForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        return redirect(form.save(request.user, question))
    page_obj = paginate(with_user_vote(Answer.objects.for_question(question), request.user,
                                      AnswerLike, 'answer_id'), request, ANSWER_PAGE_SIZE)
    return render(request, 'questions/question.html', {
        'question': question, 'answers': page_obj.object_list, 'page_obj': page_obj, 'form': form,
        'realtime': {'url': settings.CENTRIFUGO_WS_URL, 'token': connection_token(request.user),
                     'channel': f'questions:{question.pk}', 'page': page_obj.number, 'pageSize': ANSWER_PAGE_SIZE,
                     'tokenUrl': reverse('questions:realtime_token'),
                     'answerUrl': reverse('questions:answer_fragment', args=[question.pk, 0])},
    })


@login_required
def ask(request):
    form = QuestionForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        return redirect(form.save(request.user))
    return render(request, 'questions/ask.html', {'form': form})


def ajax_form_response(form):
    if form.is_valid():
        return JsonResponse(form.save())
    return JsonResponse({'errors': form.errors}, status=400)


@ajax_post
def vote(request, kind, object_id):
    model = Question if kind == 'question' else Answer
    target = model.objects.filter(pk=object_id).first()
    if target is None:
        return JsonResponse({'errors': {'__all__': ['Объект не найден.']}}, status=404)
    return ajax_form_response(VoteForm(request.POST, target=target, user=request.user))


@ajax_post
def correct_answer(request, question_id):
    question = Question.objects.filter(pk=question_id).first()
    if question is None:
        return JsonResponse({'errors': {'__all__': ['Вопрос не найден.']}}, status=404)
    if question.author_id != request.user.pk:
        return JsonResponse({'errors': {'__all__': ['Только автор вопроса может выбрать ответ.']}}, status=403)
    return ajax_form_response(CorrectAnswerForm(request.POST, question=question, user=request.user))


@require_GET
def search(request):
    text = request.GET.get('q', '').strip()[:150]
    results = Question.objects.search(text).only('id', 'title')[:8] if len(text) >= 2 else []
    return JsonResponse({'results': [{'title': q.title, 'url': q.get_absolute_url()} for q in results]})


@never_cache
@require_GET
def realtime_token(request):
    return JsonResponse({'token': connection_token(request.user)})


@never_cache
@require_GET
def answer_fragment(request, question_id, answer_id):
    answer = get_object_or_404(with_user_vote(Answer.objects.select_related('author__profile', 'question'),
                                            request.user, AnswerLike, 'answer_id'), pk=answer_id, question_id=question_id)
    page = paginate(Answer.objects.for_question(answer.question), request, ANSWER_PAGE_SIZE)
    return JsonResponse({
        'html': render_to_string('questions/partials/answer.html', {'answer': answer, 'question': answer.question}, request=request),
        'pagination': render_to_string('questions/partials/pagination.html', {'page_obj': page}, request=request),
        'count': page.paginator.count,
    })
