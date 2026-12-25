from django.apps import AppConfig


# make sure to update AppClassName and App name
class MembersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = 'apps.members'
    verbose_name = 'MEMBERS'
    label = 'members'
