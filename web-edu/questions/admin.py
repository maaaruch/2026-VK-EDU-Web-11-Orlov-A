from django.contrib import admin
from django.db import models
from django.forms import Textarea, ModelForm
from django.contrib.admin.widgets import ForeignKeyRawIdWidget
from django.urls import reverse
from django.utils.text import Truncator
from .models import Question, Answer, Tag, QuestionLike, AnswerLike


class CachedAuthorWidget(ForeignKeyRawIdWidget):
    author = None

    def label_and_url_for_value(self, value):
        if self.author is not None and str(self.author.pk) == str(value):
            opts = self.author._meta
            url = reverse(f'{self.admin_site.name}:{opts.app_label}_{opts.model_name}_change', args=[value])
            return Truncator(self.author).words(14), url
        return super().label_and_url_for_value(value)


class AnswerInlineForm(ModelForm):
    class Meta:
        model = Answer
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields['author'].widget.author = self.instance.author


class AnswerInline(admin.TabularInline):
    model = Answer
    form = AnswerInlineForm
    readonly_fields = ('rating',)

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('author')

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'author':
            kwargs['widget'] = CachedAuthorWidget(db_field.remote_field, self.admin_site, using=kwargs.get('using'))
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    fields = ('author', 'text', 'is_correct', 'rating')
    raw_id_fields = ('author',)
    extra = 0


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    readonly_fields = ('rating',)
    list_display = ('id', 'title', 'author', 'rating', 'created_at')
    search_fields = ('title', 'text', 'author__username')
    list_filter = ('created_at',)
    list_select_related = ('author',)
    raw_id_fields = ('author', 'tags')
    inlines = [AnswerInline]
    formfield_overrides = {models.CharField: {'widget': Textarea(attrs={'rows': 2, 'cols': 60})}}


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    readonly_fields = ('rating',)
    list_display = ('id', 'question', 'author', 'is_correct', 'rating', 'created_at')
    search_fields = ('text', 'author__username', 'question__title')
    list_filter = ('is_correct', 'created_at')
    list_select_related = ('author', 'question')
    raw_id_fields = ('author', 'question')


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)
    list_filter = (('name', admin.EmptyFieldListFilter),)


@admin.register(QuestionLike)
class QuestionLikeAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'question', 'value')
    search_fields = ('user__username', 'question__title')
    list_filter = ('value',)
    list_select_related = ('user', 'question')
    raw_id_fields = ('user', 'question')


@admin.register(AnswerLike)
class AnswerLikeAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'answer', 'value')
    search_fields = ('user__username', 'answer__text')
    list_filter = ('value',)
    list_select_related = ('user', 'answer')
    raw_id_fields = ('user', 'answer')
