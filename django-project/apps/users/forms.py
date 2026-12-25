# coding=utf-8
from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import AuthenticationForm, UserChangeForm, UserCreationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from .models import User


class LoginForm(AuthenticationForm):
    """Email + password login form."""

    email = forms.EmailField(
        label=_("Email"),
        max_length=254,
        widget=forms.EmailInput(
            attrs={
                "autofocus": True,
                "autocomplete": "email",
            }
        ),
    )
    password = forms.CharField(
        label=_("Password"),
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "current-password",
            }
        ),
    )

    error_messages = {
        "invalid_login": _(
            "Please enter a correct %(username)s and password."
        ),
        "inactive": _("This account is inactive."),
    }

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        # AuthenticationForm defines a username field; email is the only
        # login identifier in this project.
        self.fields.pop("username", None)

    def clean(self):
        email = self.cleaned_data.get("email")
        password = self.cleaned_data.get("password")

        if email and password:
            self.user_cache = authenticate(
                self.request,
                username=email,
                password=password,
            )
            if self.user_cache is None:
                raise self.get_invalid_login_error()
            self.confirm_login_allowed(self.user_cache)

        return self.cleaned_data


class CustomUserForm(UserCreationForm):
    class Meta:
        model = User
        fields = [
            'email',
            'password1',
            'password2',
            'status',
            'role',
            'is_staff',
            'is_superuser',
        ]
        labels = {
            'email': 'Email',
            'password1': 'Password',
            'password2': 'Confirm Password',
            'status': 'Status',
            'role': 'Role',
            'is_staff': 'Staff',
            'is_superuser': 'Superuser',
        }
        widgets = {
            'status': forms.Select(),
            'role': forms.Select(),
            'is_staff': forms.CheckboxInput(
                attrs={
                    'class': 'w3-check',
                }
            ),
            'is_superuser': forms.CheckboxInput(
                attrs={
                    'class': 'w3-check',
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].label = 'Password'
        self.fields['password2'].label = 'Confirm Password'
        css_class = 'form-control w3-input w3-border w3-margin-bottom'

        for field in self.fields.values():
            field.widget.attrs['class'] = (
                f"{field.widget.attrs.get('class', '')} {css_class}"
            ).strip()
            field.help_text = None


class CustomUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"


class SuperUserCreationForm(forms.ModelForm):
    """
    Form for creating the first superuser.
    """
    password1 = forms.CharField(
        label='Password',
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": 'new-password'}),
        validators=[validate_password],
    )
    password2 = forms.CharField(
        label='Confirm Password',
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": 'new-password'}),
    )

    class Meta:
        model = User
        fields = ("email",)

    def clean(self):
        """Validate that password1 and password2 match."""
        cleaned_data = super().clean()
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if password1 and password2 and password1 != password2:
            raise ValidationError('Passwords do not match.')

        return cleaned_data
