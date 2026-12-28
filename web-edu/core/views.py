from django.contrib import auth, messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import SignupForm, ProfileForm


def safe_next(request):
    target = request.POST.get('next', request.GET.get('next', '/'))
    if url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()},
                                       require_https=request.is_secure()):
        return target
    return '/'


def login(request):
    if request.user.is_authenticated:
        return render(request, 'core/login.html', {'next': safe_next(request)})
    form = AuthenticationForm(request, data=request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        auth.login(request, form.get_user())
        return redirect(safe_next(request))
    return render(request, 'core/login.html', {'form': form, 'next': safe_next(request)})


def signup(request):
    form = SignupForm(request.POST if request.method == 'POST' else None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        auth.login(request, form.save())
        return redirect('questions:index')
    return render(request, 'core/signup.html', {'form': form})


@login_required
def profile(request):
    form = ProfileForm(request.POST if request.method == 'POST' else None,
                       request.FILES or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Профиль сохранён.')
        return redirect('core:profile')
    return render(request, 'core/profile.html', {'form': form})


@require_POST
def logout(request):
    target = safe_next(request)
    auth.logout(request)
    return redirect(target)


def csrf_failure(request, reason=''):
    from django.http import JsonResponse
    from django.views.csrf import csrf_failure as default_failure
    match = request.resolver_match
    if match and match.namespace == 'questions' and match.url_name in (
            'question_vote', 'answer_vote', 'correct_answer'):
        return JsonResponse({'errors': {'__all__': ['Ошибка CSRF. Обновите страницу и повторите действие.']}}, status=403)
    return default_failure(request, reason=reason)
