from uuid import UUID

from django.db import migrations, models


def normalize_ids(apps, schema_editor):
    Profile = apps.get_model('accounts', 'UserProfile')
    seen, normalized, errors = {}, [], []
    for pk, raw in Profile.objects.using(schema_editor.connection.alias).values_list('pk', 'keycloak_id'):
        if raw is None or not raw.strip():
            normalized.append((pk, None))
            continue
        try:
            value = str(UUID(raw.strip()))
        except (ValueError, TypeError, AttributeError):
            errors.append(f'Профиль {pk}: невалидный UUID')
            continue
        if value in seen:
            errors.append(f'Профили {seen[value]}, {pk}: повтор UUID')
        seen[value] = pk
        normalized.append((pk, value))
    if errors:
        raise RuntimeError('Привязки Keycloak требуют исправления до миграции: ' + '; '.join(errors))
    for pk, value in normalized:
        Profile.objects.using(schema_editor.connection.alias).filter(pk=pk).update(keycloak_id=value)


class Migration(migrations.Migration):
    dependencies = [('accounts', '0001_initial')]
    operations = [
        migrations.RunPython(normalize_ids, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='userprofile', name='keycloak_id',
            field=models.UUIDField('Идентификатор Keycloak', null=True, blank=True, unique=True),
        ),
    ]
