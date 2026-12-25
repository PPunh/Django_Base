from .models import Profile


DEFAULT_THEME = Profile.THEME_BLUE
THEME_NAMES = Profile.THEME_NAMES


def _allowed_themes():
    return {value for value, _label in Profile.COLOR_CHOICES}


def theme_context(request):
    """Provide the validated theme for the current user or guest session."""
    allowed_themes = _allowed_themes()
    theme_color = None

    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated:
        try:
            theme_color = user.profile.theme_color
        except Profile.DoesNotExist:
            theme_color = None

    if theme_color not in allowed_themes:
        session = getattr(request, 'session', None)
        theme_color = session.get('theme_color') if session is not None else None

    if theme_color not in allowed_themes:
        theme_color = DEFAULT_THEME

    return {
        'theme_color': theme_color,
        'theme_name': THEME_NAMES.get(theme_color, 'blue'),
    }
