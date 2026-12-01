from django.core.paginator import Paginator, PageNotAnInteger, EmptyPage


QUESTION_PAGE_SIZE = 20
ANSWER_PAGE_SIZE = 30


def paginate(objects_list, request, per_page):
    paginator = Paginator(objects_list, per_page)
    try:
        page = paginator.page(request.GET.get('page', 1))
    except (PageNotAnInteger, EmptyPage):
        page = paginator.page(1)
    page.page_range = paginator.get_elided_page_range(page.number, on_each_side=2, on_ends=1)
    return page

