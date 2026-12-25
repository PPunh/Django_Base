# coding = utf-8
from django.urls import reverse, resolve, NoReverseMatch, Resolver404
from django import template
from django.utils import translation

# Register template library
register = template.Library()

@register.filter
def get_obj_attr(obj, attr_path):
    """
        Get attribute from object by payh like "members.name" or "members__name"
    """
    try:
        # Change __ to . for nested attribute
        # Example: members__name -> members.name
        path = attr_path.replace('__', '.')
        for part in path.split('.'):
            obj = getattr(obj, part)
        return obj

    except (AttributeError, TypeError):
        return ""

@register.simple_tag(takes_context=True)
def change_lang(context, lang=None, *args, **kwargs):
    # Change language custom tag
    path = context['request'].path
    try:
        url_paths = resolve(path)
        with translation.override(lang):
            new_url = reverse(
                url_paths.view_name,
                args = url_paths.args,
                kwargs = url_paths.kwargs
            )
        return new_url
    except Exception:
        return path
