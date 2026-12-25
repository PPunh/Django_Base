# coding = utf-8
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import IntegrityError, models, transaction
from django.utils.translation import gettext_lazy as _

class TimeStampedModel(models.Model):
    """
    Abstract base model with created/update timestamps.
    """
    created_at = models.DateTimeField(
        auto_now_add = True,
        db_index = True,
        verbose_name = _("Created At")
    )
    updated_at = models.DateTimeField(
        auto_now = True,
        verbose_name = _("Updated At")
    )

    class Meta:
        abstract = True

class PictureModel(models.Model):
    """ Abstract base model for profile picture """
    profile_picture = models.ImageField(
        upload_to = "profile/%Y/%m/",
        blank = True, null = True,
        verbose_name = _("Profile Picture")
    )
    class Meta:
        abstract = True

class AuditTableModel(models.Model):
    """
    Abstract audit fields.
    pass user explicitly when saving from service/view:
        obj.save(user.request.user)
    Aboid hidden thread-local access inside model.save()
    """
    created_at = models.DateTimeField(
        auto_now_add = True,
        db_index = True,
        verbose_name = _("Create Date")
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete = models.SET_NULL,
        null = True, blank = True,
        related_name = "%(app_label)s_%(class)s_created_by",
        verbose_name = _("Created By")
    )
    modified_at = models.DateTimeField(
        auto_now = True,
        verbose_name = _("Modified Date")
    )
    modified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete = models.SET_NULL,
        blank = True, null = True,
        related_name = "%(app_label)s_%(class)s_modified_by",
        verbose_name = _("Modified By")
    )

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        if user and user.is_authenticated:
            if self._state.adding and not self.created_by_id:
                self.created_by = user
            self.modified_by = user

        super().save(*args, **kwargs)


class Province(models.Model):
    PROVINCE_CHOICE = [
        ('Phongsaly', _('Phongsaly')),
        ('Luangnamtha', _('Luangnamtha')),
        ('Borkeo', _('Borkeo')),
        ('Oudomxay', _('Oudomxay')),
        ('Xayaburi', _('Xayaburi')),
        ('Luangprabang', _('Luangprabang')),
        ('Houaphan', _('Houaphan')),
        ('Xiangkhouang', _('Xiangkhouang')),
        ('Vientiane Province', _('Vientiane Province')),
        ('Vientiane Capital', _('Vientiane Capital')),
        ('Xaisomboun', _('Xaisomboun')),
        ('Borlikhamxai', _('Borlikhamxai')),
        ('Khammouan', _('Khammouan')),
        ('Salavan',_('Salavan')),
        ('Champasak', _('Champasak')),
        ('Attapeu', _('Attapeu')),
    ]
    name = models.CharField(
        max_length=50,
        choices=PROVINCE_CHOICE,
        verbose_name=_("Province"))

    class Meta:
        verbose_name = _('Province')
        verbose_name_plural = _('Provinces')
        ordering = ['id']

    def __str__(self):
        return str(self.get_name_display())


class PersonalInfo(PictureModel, TimeStampedModel):
    """
    Central person Information
    """
    phone_regex = RegexValidator(
        regex=r"^\d{8}$",
        message=_("Phone number must be exactly 8 digits"),
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete = models.SET_NULL,
        blank = True, null = True,
        related_name = "personal_info",
        verbose_name = _("User Account")
    )
    name = models.CharField(
        max_length = 50,
        verbose_name = _("Name")
    )
    surname = models.CharField(
        max_length = 50,
        verbose_name = _("Surname")
    )
    phone_number = models.CharField(
        max_length = 8,
        unique = True,
        validators = [phone_regex],
        verbose_name = _("Phone Number")
    )
    village = models.CharField(
        max_length = 50,
        blank = True, null = True,
        verbose_name = _("Village")
    )
    district = models.CharField(
        max_length = 50,
        blank = True, null = True,
        verbose_name = _("District")
    )
    province = models.ForeignKey(
        Province,
        on_delete = models.SET_NULL,
        blank = True, null = True,
        related_name = "personal_infos",
        verbose_name = "Provinces"
    )

    class Meta:
        verbose_name = _("Personal Information")
        verbose_name_plural = _("Personal Informations")

    def __str__(self):
        return f"{self.name} {self.surname}".strip()


class CodeGeneration(models.Model):
    code = models.CharField(
        max_length = 50,
        unique = True,
        blank = True, null = True,
        verbose_name = _("Code")
    )
    class Meta:
        abstract = True

    def generate_code(self, prefix = None, start_number = 1):
        if not self.code:
            if not prefix:
                # Default prefix from class name if not provided
                prefix = self.__class__.__name__.upper()[:3]

            with transaction.atomic():
                # Lock the table to prevent race condition
                last_obj = self.__class__.objects.select_for_update().order_by('-code').first()

                if last_obj and last_obj.code:
                    try:
                        # Assumes code format is PRE-NUMBER
                        content = last_obj.code.split('-')[-1]
                        last_number = int(content)
                        new_number = last_number + 1
                    except (ValueError, IndexError):
                        new_number = start_number
                else:
                    new_number = start_number
                self.code = f"{prefix} - {new_number}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.generate_code()
        super().save(*args, **kwargs)
