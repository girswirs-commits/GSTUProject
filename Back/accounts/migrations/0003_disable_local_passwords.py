from django.contrib.auth.hashers import make_password
from django.db import migrations


def disable_local_auth(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    users = User.objects.using(schema_editor.connection.alias)
    # Вход только через OIDC. Смена hash завершает прежние Django-сессии.
    # После нового входа staff/permissions назначает политика проверенных ролей.
    for pk in users.values_list('pk', flat=True).iterator():
        users.filter(pk=pk).update(password=make_password(None), is_staff=False, is_superuser=False)


class Migration(migrations.Migration):
    dependencies = [('accounts', '0002_unique_keycloak_uuid')]
    operations = [migrations.RunPython(disable_local_auth, migrations.RunPython.noop)]
