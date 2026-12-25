# coding=utf-8
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import AuditTableModel, PersonalInfo, CodeGeneration


class MemberModel(AuditTableModel, CodeGeneration):
    code = models.CharField(
        max_length = 30,
        unique = True,
        blank = True, null = True,
        verbose_name = "Code"
    )
    personal_info = models.OneToOneField(
        PersonalInfo,
        on_delete = models.PROTECT,
        related_name = "member",
        # Temperary
        blank = True, null = True,
        verbose_name = _("Personal Information")
    )

    class Meta:
        verbose_name = _("Member")
        verbose_name_plural = _("Members")

    def __str__(self):
        return f"{self.code or self.pk} - {self.personal_info.name}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.generate_code(prefix = "MEM", start_number = 100001)

        super().save(*args, **kwargs)
