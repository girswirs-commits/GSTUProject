import uuid
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='User',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False, verbose_name='UUID пользователя')),
                ('email', models.EmailField(max_length=255, unique=True, verbose_name='Корпоративная электронная почта')),
                ('keycloak_id', models.CharField(blank=True, max_length=64, null=True, unique=True, verbose_name='Идентификатор Keycloak sub')),
                ('role', models.CharField(choices=[('user', 'Пользователь'), ('admin', 'Администратор')], default='user', max_length=20, verbose_name='Роль в системе')),
                ('group_name', models.CharField(blank=True, max_length=50, null=True, verbose_name='Учебная группа / кафедра')),
                ('is_blocked', models.BooleanField(default=False, verbose_name='Флаг блокировки')),
                ('blocked_reason', models.TextField(blank=True, null=True, verbose_name='Причина блокировки')),
                ('blocked_at', models.DateTimeField(blank=True, null=True, verbose_name='Дата и время блокировки')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='Дата обновления')),
            ],
            options={
                'verbose_name': 'Пользователь',
                'verbose_name_plural': 'Пользователи',
                'db_table': 'app"."users',
                'managed': False,
            },
        ),
    ]
