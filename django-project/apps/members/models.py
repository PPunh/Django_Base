# coding=utf-8
from django.db import models
from django.utils.translation import gettext_lazy as _
from apps.common.models import PersonalInfoModel, AuditTableModel, AutoGenerateCode

class MemberModel(AuditTableModel, AutoGenerateCode):
    member = models.OneToOneField(
        PersonalInfoModel,
        on_delete = models.CASCADE,
        related_name = "member_info",
        verbose_name = _("Member Info")
    )
