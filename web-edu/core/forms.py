from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.core.validators import FileExtensionValidator
from django.db import transaction

from .models import Profile

User = get_user_model()


class AvatarForm(forms.Form):
    avatar = forms.ImageField(label='Аватар', required=False,
        validators=[FileExtensionValidator(['png', 'jpg', 'jpeg'])],
        help_text='PNG или JPEG, до 5 МБ.')

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if avatar and avatar.size > 5 * 1024 * 1024:
            raise forms.ValidationError('Размер аватара не должен превышать 5 МБ.')
        if avatar and avatar.image.format not in ('PNG', 'JPEG'):
            raise forms.ValidationError('Выберите изображение PNG или JPEG.')
        return avatar


class SignupForm(UserCreationForm, AvatarForm):
    email = forms.EmailField(label='Электронная почта')
    first_name = forms.CharField(label='Имя', max_length=150)

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'password1', 'password2', 'avatar')

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            Profile.objects.create(user=user, avatar=self.cleaned_data.get('avatar') or '')
        return user


class ProfileForm(forms.ModelForm, AvatarForm):
    email = forms.EmailField(label='Электронная почта')
    first_name = forms.CharField(label='Имя', max_length=150)

    class Meta:
        model = User
        fields = ('email', 'first_name', 'avatar')

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            profile, _ = Profile.objects.get_or_create(user=user)
            if self.cleaned_data.get('avatar'):
                profile.avatar = self.cleaned_data['avatar']
                profile.save(update_fields=['avatar'])
        return user
