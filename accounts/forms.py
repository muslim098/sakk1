"""
User registration and admin change forms for the accounts application.

Extends Django's built-in UserCreationForm and UserChangeForm to include
the SakanMatch-specific fields (role, gender, questionnaire status).
"""

from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from .models import CustomUser


class CustomUserCreationForm(UserCreationForm):
    """Registration form that adds role and gender fields and requires name/email."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['first_name'].required = True
        self.fields['last_name'].required = True
        self.fields['email'].required = True

    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = ('username', 'email', 'first_name', 'last_name', 'role', 'gender')


class CustomUserChangeForm(UserChangeForm):
    """Admin change form that exposes all SakanMatch-specific user fields."""

    class Meta:
        model = CustomUser
        fields = (
            'username', 'email', 'first_name', 'last_name',
            'role', 'gender', 'is_questionnaire_completed',
        )
