# coding = utf-8
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils.translation import gettext_lazy as _
from apps.common.models import TimeStampedModel


class UserManager(BaseUserManager):
    """Manager for users that use email as the login identifier."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("The email field must be set.")

        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", self.model.Role.ADMIN)
        extra_fields.setdefault("status", self.model.Status.ACTIVE)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """
    Account model for authentication and authorization only.
    Personal data (name, phone, address, photo) belongs to PersonalInfo.
    """

    username = None

    email = models.EmailField(
        verbose_name=_("Email Address"),
        max_length=60,
        unique=True,
        error_messages={
            "unique": _("A user with that email address already exists.")
        },
    )

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        ACTIVE = "active", _("Active")
        INACTIVE = "inactive", _("Inactive")
        SUSPENDED = "suspended", _("Suspended")

    class Role(models.TextChoices):
        ADMIN = "admin", _("Admin")
        MANAGER = "manager", _("Manager")
        STAFF = "staff", _("Staff")
        MEMBER = "member", _("Member")
        USER = "user", _("User")

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
        verbose_name=_("Status"),
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.USER,
        db_index=True,
        verbose_name=_("Role"),
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = _("User")
        verbose_name_plural = _("Users")

    def save(self, *args, **kwargs):
        self.is_active = self.status == self.Status.ACTIVE

        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "status" in update_fields:
            kwargs["update_fields"] = set(update_fields) | {"is_active"}

        super().save(*args, **kwargs)

    @property
    def is_login_allowed(self):
        return self.status == self.Status.ACTIVE

    def has_role(self, *roles):
        return self.role in roles

    def __str__(self):
        return self.email


class Profile(TimeStampedModel):
    """
        User UI preference only.
    """

    LANGUAGE_CHOICES = [
        ("en", _("English")),
        ("lo", _("Lao")),
    ]

    THEME_BLUE = "w3-theme-blue.css"
    THEME_DARK = "w3-theme-dark.css"

    COLOR_CHOICES = [
        (THEME_BLUE, _("Blue")),
        (THEME_DARK, _("Dark")),
    ]

    THEME_NAMES = {
        THEME_BLUE: "blue",
        THEME_DARK: "dark",
    }

    user = models.OneToOneField(
        "users.User",
        on_delete = models.CASCADE,
        related_name = "profile",
        verbose_name = _("User")
    )
    theme_color = models.CharField(
        max_length = 50,
        choices = COLOR_CHOICES,
        default = THEME_BLUE,
        verbose_name = _("theme")
    )
    language = models.CharField(
        max_length = 2,
        choices = LANGUAGE_CHOICES,
        default = "en",
        verbose_name = _("Language"),
    )

    class Meta:
        verbose_name = _("Profile")
        verbose_name_plural = _("Profiles")

    def __str__(self):
        return f"Profile of {self.user.email}"
