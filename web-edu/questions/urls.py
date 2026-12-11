from django.urls import path
from . import views

app_name = 'questions'

urlpatterns = [
    path('search/', views.search, name='search'),
    path('realtime/token/', views.realtime_token, name='realtime_token'),
    path('question/<int:question_id>/answer/<int:answer_id>/', views.answer_fragment, name='answer_fragment'),
    path('question/<int:object_id>/vote/', views.vote, {'kind': 'question'}, name='question_vote'),
    path('answer/<int:object_id>/vote/', views.vote, {'kind': 'answer'}, name='answer_vote'),
    path('question/<int:question_id>/correct/', views.correct_answer, name='correct_answer'),
    path('', views.index, name='index'),
    path('hot/', views.hot, name='hot'),
    path('tag/<str:tag>/', views.tag, name='tag'),
    path('question/<int:question_id>/', views.question, name='question'),
    path('ask/', views.ask, name='ask'),
]
