from functools import wraps
from django.http import JsonResponse


def ajax_post(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if request.method != 'POST':
            response = JsonResponse({'errors': {'__all__': ['Используйте POST.']}}, status=405)
            response['Allow'] = 'POST'
            return response
        if not request.user.is_authenticated:
            return JsonResponse({'errors': {'__all__': ['Войдите, чтобы выполнить действие.']}}, status=401)
        return view(request, *args, **kwargs)
    return wrapped
