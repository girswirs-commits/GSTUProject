"""
Контекстный процессор для HTML-шаблонов.
Автоматически добавляет статус пользователя в контекст каждой страницы сайта,
чтобы в шаблонах не приходилось каждый раз вручную проверять права админа или блокировку.
"""


def auth_roles(request):
    """
    Прокидывает во все шаблоны:
    - user_profile: объект профиля
    - is_admin_user: True/False — является ли пользователь админом/лаборантом
    - is_user_blocked: True/False — заблокирован ли пользователь за просрочку
    """
    # Если гость не залогинен — ставим значения по умолчанию
    if not request.user.is_authenticated:
        return {
            'user_profile': None,
            'is_admin_user': False,
            'is_user_blocked': False,
        }

    # Если пользователь авторизован — достаем его профиль
    profile = getattr(request.user, 'profile', None)

    # Проверяем роль админа (либо через profile.role, либо через стандартный is_staff)
    is_admin = profile.role == 'admin' if profile else request.user.is_staff

    # Проверяем, не заблокирован ли студент
    is_blocked = profile.is_blocked if profile else False

    return {
        'user_profile': profile,
        'is_admin_user': is_admin,
        'is_user_blocked': is_blocked,
    }
