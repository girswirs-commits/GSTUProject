from django.db import migrations, models


def student_role(apps, schema_editor):
    apps.get_model('accounts', 'UserProfile').objects.using(schema_editor.connection.alias).filter(role='user').update(role='student')


def legacy_role(apps, schema_editor):
    apps.get_model('accounts', 'UserProfile').objects.using(schema_editor.connection.alias).filter(role__in=['student', 'teacher']).update(role='user')


class Migration(migrations.Migration):
    dependencies = [('accounts', '0002_unique_keycloak_uuid')]
    operations = [
        migrations.RunPython(student_role, legacy_role),
        migrations.AlterField(
            model_name='userprofile', name='role',
            field=models.CharField('Роль в системе', max_length=10, default='student', choices=[
                ('student', 'Студент'), ('teacher', 'Преподаватель'), ('admin', 'Администратор'),
            ]),
        ),
    ]
