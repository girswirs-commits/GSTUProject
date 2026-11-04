"""
Команда первоначального заполнения базы данных тестовыми данными:
'python manage.py init_data'.
Она выполняется автоматически при старте Docker, чтобы сайт не был пустым.
Создает двух пользователей (админа и студента), основные категории и реалистичное
оборудование лаборатории кафедры (платы STM32, одноплатники Raspberry Pi, осциллографы и т.д.).
"""

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from equipment.models import Category, Equipment

User = get_user_model()


class Command(BaseCommand):
    help = 'Инициализирует тестовые данные (пользователи, категории, оборудование кафедры)'

    def handle(self, *args, **options):
        self.stdout.write("Проверка и инициализация демонстрационных данных...")

        # ------------------------------------------------------------------
        # 1. Создаем начальных пользователей, если их еще нет в базе
        # ------------------------------------------------------------------
        admin_user, created_admin = User.objects.get_or_create(
            email='admin@gstu.by',
            defaults={
                'username': 'admin@gstu.by',
                'first_name': 'Иван',
                'last_name': 'Администраторов',
                'is_staff': True,
                'is_superuser': True,
            }
        )
        if created_admin:
            admin_user.set_password('admin')
            admin_user.save()
            admin_user.profile.role = 'admin'
            admin_user.profile.group_name = 'Кафедра ИТ'
            admin_user.profile.save()
            self.stdout.write(self.style.SUCCESS("✓ Создан пользователь-администратор: admin@gstu.by (пароль: admin)"))

        student_user, created_student = User.objects.get_or_create(
            email='student@gstu.by',
            defaults={
                'username': 'student@gstu.by',
                'first_name': 'Петр',
                'last_name': 'Студентов',
            }
        )
        if created_student:
            student_user.set_password('student')
            student_user.save()
            student_user.profile.role = 'user'
            student_user.profile.group_name = 'ИТ-31'
            student_user.profile.save()
            self.stdout.write(self.style.SUCCESS("✓ Создан тестовый студент: student@gstu.by (пароль: student123)"))

        # ------------------------------------------------------------------
        # 2. Создаем категории приборов
        # ------------------------------------------------------------------
        categories_data = [
            ('Микроконтроллеры и платы', 'microcontrollers'),
            ('Одноплатные компьютеры', 'single-board-computers'),
            ('Измерительные приборы', 'measuring-instruments'),
            ('Сенсоры и датчики', 'robotics-sensors'),
            ('Сетевое оборудование', 'network-devices'),
        ]
        cat_objs = {}
        for name, slug in categories_data:
            cat, _ = Category.objects.get_or_create(slug=slug, defaults={'name': name})
            cat_objs[slug] = cat

        # ------------------------------------------------------------------
        # 3. Добавляем реальное оборудование лаборатории
        # ------------------------------------------------------------------
        equipment_data = [
            (
                'Отладочная плата STM32 Nucleo-F446RE',
                'MC-STM32-01',
                'microcontrollers',
                'Плата с микроконтроллером ARM Cortex-M4, встроенный программатор ST-LINK/V2-1, поддержка mbed.',
                'available'
            ),
            (
                'Плата ESP32-WROOM-32 DevKit v1',
                'MC-ESP32-02',
                'microcontrollers',
                'Двухъядерный процессор Xtensa 32-bit LX6, встроенный Wi-Fi 802.11 b/g/n и Bluetooth v4.2 BR/EDR/BLE.',
                'available'
            ),
            (
                'Одноплатный компьютер Raspberry Pi 5 8GB',
                'SBC-RPI5-01',
                'single-board-computers',
                'Процессор Broadcom BCM2712 2.4GHz quad-core 64-bit ARM Cortex-A76, 8GB LPDDR4X, PCIe 2.0 x1 интерфейс.',
                'available'
            ),
            (
                'Компьютер для ИИ NVIDIA Jetson Nano 4GB',
                'SBC-JET-01',
                'single-board-computers',
                '128-ядерный графический процессор Maxwell, 4-ядерный ARM A57, 4 ГБ 64-разрядной памяти LPDDR4 для нейросетей.',
                'available'
            ),
            (
                'Цифровой 4-канальный осциллограф Rigol DS1054Z',
                'INS-RIG-01',
                'measuring-instruments',
                'Полоса пропускания 50 МГц, 4 аналоговых канала, частота дискретизации 1 Гвыб/с, глубина памяти 24 Мб.',
                'available'
            ),
            (
                'Логический анализатор USB Saleae Logic 8',
                'INS-LOG-01',
                'measuring-instruments',
                '8 каналов, частота дискретизации до 100 Мвыб/с, поддержка протоколов SPI, I2C, UART, CAN, 1-Wire.',
                'available'
            ),
            (
                'Лабораторный блок питания Korad KA3005D',
                'INS-PWR-01',
                'measuring-instruments',
                'Регулируемое напряжение 0-30 В, ток 0-5 А, цифровая индикация, защита от КЗ и перегрузки.',
                'available'
            ),
            (
                'Комплект датчиков и модулей Sensor Kit (37 предметов)',
                'SEN-KIT-01',
                'robotics-sensors',
                'Набор включает датчики температуры, влажности DHT11, ультразвуковой HC-SR04, гироскоп MPU-6050 и реле.',
                'available'
            ),
            (
                'Управляемый коммутатор Cisco Catalyst 2960-24TT',
                'NET-SW-01',
                'network-devices',
                '24 порта 10/100 Fast Ethernet, 2 порта Gigabit Ethernet 10/100/1000, поддержка VLAN 802.1Q.',
                'maintenance'
            ),
        ]

        created_eq = 0
        for name, inv_num, cat_slug, desc, status in equipment_data:
            # get_or_create защищает от дублирования, если команду запустят повторно
            _, created = Equipment.objects.get_or_create(
                inventory_number=inv_num,
                defaults={
                    'name': name,
                    'category': cat_objs[cat_slug],
                    'description': desc,
                    'status': status,
                    'is_active': True,
                }
            )
            if created:
                created_eq += 1

        self.stdout.write(self.style.SUCCESS(f"✓ Добавлено единиц оборудования: {created_eq}"))
