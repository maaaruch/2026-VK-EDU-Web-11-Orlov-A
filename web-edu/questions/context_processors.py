from .sidebar import cached, popular_tags, best_members


def sidebar(request):
    return {'sidebar_tags': cached('sidebar:tags', popular_tags),
            'sidebar_members': cached('sidebar:members', best_members)}
