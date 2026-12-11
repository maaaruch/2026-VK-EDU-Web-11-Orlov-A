from django import forms
from django.db import transaction

from .models import Question, Answer, Tag, QuestionLike, AnswerLike
from django.core.validators import validate_unicode_slug


class QuestionForm(forms.ModelForm):
    tags = forms.CharField(label='Теги', help_text='Не более 3 тегов через запятую.', max_length=152)

    class Meta:
        model = Question
        fields = ('title', 'text', 'tags')
        widgets = {'text': forms.Textarea(attrs={'rows': 6})}

    def clean_tags(self):
        tags = list(dict.fromkeys(tag.strip() for tag in self.cleaned_data['tags'].split(',') if tag.strip()))
        if not 1 <= len(tags) <= 3:
            raise forms.ValidationError('Укажите от 1 до 3 тегов.')
        for tag in tags:
            if len(tag) > 50:
                raise forms.ValidationError('Тег должен содержать до 50 символов.')
            validate_unicode_slug(tag)
        return tags

    @transaction.atomic
    def save(self, user):
        question = Question.objects.create(author=user, title=self.cleaned_data['title'], text=self.cleaned_data['text'])
        question.tags.set([Tag.objects.get_or_create(name=name)[0] for name in self.cleaned_data['tags']])
        return question


class AnswerForm(forms.ModelForm):
    class Meta:
        model = Answer
        fields = ('text',)
        widgets = {'text': forms.Textarea(attrs={'rows': 6})}

    def save(self, user, question):
        answer = super().save(commit=False)
        answer.author = user
        answer.question = question
        answer.save()
        from .tasks import publish_answer, notify_question_author
        transaction.on_commit(lambda: publish_answer.delay(answer.pk))
        transaction.on_commit(lambda: notify_question_author.delay(answer.pk))
        return answer


class VoteForm(forms.Form):
    value = forms.TypedChoiceField(choices=((1, 'Лайк'), (-1, 'Дизлайк')), coerce=int)

    def __init__(self, *args, target, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.target = target
        self.user = user

    @transaction.atomic
    def save(self):
        target = type(self.target).objects.select_for_update().get(pk=self.target.pk)
        if isinstance(target, Question):
            model, relation = QuestionLike, {'question': target}
        else:
            model, relation = AnswerLike, {'answer': target}
        vote = model.objects.filter(user=self.user, **relation).first()
        old = vote.value if vote else 0
        value = self.cleaned_data['value']
        if old == value:
            vote.delete()
            value = 0
        elif vote:
            vote.value = value
            vote.save(update_fields=['value'])
        else:
            model.objects.create(user=self.user, value=value, **relation)
        target.refresh_from_db(fields=['rating'])
        return {'rating': target.rating, 'vote': value}


class CorrectAnswerForm(forms.Form):
    answer_id = forms.IntegerField(min_value=1)
    correct = forms.TypedChoiceField(choices=(('true', 'Да'), ('false', 'Нет')), coerce=lambda value: value == 'true')

    def __init__(self, *args, question, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.question = question
        self.user = user

    def clean(self):
        data = super().clean()
        if self.question.author_id != self.user.pk:
            raise forms.ValidationError('Только автор вопроса может выбрать правильный ответ.')
        self.answer = Answer.objects.filter(pk=data.get('answer_id'), question=self.question).first()
        if self.answer is None:
            raise forms.ValidationError('Ответ не найден в этом вопросе.')
        return data

    @transaction.atomic
    def save(self):
        Question.objects.select_for_update().get(pk=self.question.pk)
        if self.cleaned_data['correct']:
            Answer.objects.filter(question=self.question, is_correct=True).update(is_correct=False)
        self.answer.is_correct = self.cleaned_data['correct']
        self.answer.save(update_fields=['is_correct'])
        return {'answer_id': self.answer.pk, 'correct': self.answer.is_correct}
