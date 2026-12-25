# coding=utf-8
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from . import models
from .forms import CustomUserChangeForm, CustomUserForm


class ProfileAdmin(admin.ModelAdmin):
    model = models.Profile


class ProfileInline(admin.StackedInline):
    model = models.Profile
    can_delete = False


@admin.register(models.User)
class UserAdmin(BaseUserAdmin):
    model = models.User
    form = CustomUserChangeForm
    add_form = CustomUserForm
    inlines = (ProfileInline,)
    readonly_fields = ('is_active',)

    list_display = (
        'email',
        'status',
        'role',
        'is_active',
        'is_staff',
    )
    list_filter = (
        'status',
        'role',
        'is_active',
        'is_staff',
        'is_superuser',
    )
    search_fields = ('email', 'first_name', 'last_name')
    ordering = ('email',)

    fieldsets = (
        (None, {
            'fields': ('email', 'password'),
        }),
        (_('Personal info'), {
            'fields': ('first_name', 'last_name'),
        }),
        (_('Account status'), {
            'fields': ('status', 'is_active'),
        }),
        (_('Role and permissions'), {
            'fields': (
                'role',
                'is_staff',
                'is_superuser',
                'groups',
                'user_permissions',
            ),
        }),
        (_('Important dates'), {
            'fields': ('last_login', 'date_joined'),
        }),
    )

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': (
                'email',
                'status',
                'role',
                'is_staff',
                'is_superuser',
                'password1',
                'password2',
            ),
        }),
    )


admin.site.register(models.Profile, ProfileAdmin)
