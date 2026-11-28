from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.shortcuts import get_object_or_404, render, redirect
from .models import Question, Answer, Tag, QuestionLike, AnswerLike
from .pagination import paginate
from .forms import QuestionForm, AnswerForm, VoteForm, CorrectAnswerForm
from .managers import with_user_vote


def question_list(request, queryset, template, **context):
    page_obj = paginate(with_user_vote(queryset, request.user, QuestionLike, "question_id"), request)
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
                                      AnswerLike, 'answer_id'), request)
    return render(request, 'questions/question.html', {
        'question': question, 'answers': page_obj.object_list, 'page_obj': page_obj, 'form': form,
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


@require_POST
def vote(request, kind, object_id):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Войдите, чтобы голосовать.'}, status=401)
    model = Question if kind == 'question' else Answer
    target = model.objects.filter(pk=object_id).first()
    if target is None:
        return JsonResponse({'error': 'Объект не найден.'}, status=404)
    return ajax_form_response(VoteForm(request.POST, target=target, user=request.user))


@require_POST
def correct_answer(request, question_id):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Войдите, чтобы выбрать ответ.'}, status=401)
    question = Question.objects.filter(pk=question_id).first()
    if question is None:
        return JsonResponse({'error': 'Вопрос не найден.'}, status=404)
    if question.author_id != request.user.pk:
        return JsonResponse({'error': 'Только автор вопроса может выбрать ответ.'}, status=403)
    return ajax_form_response(CorrectAnswerForm(request.POST, question=question, user=request.user))
