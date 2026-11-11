"""
Команда первоначального заполнения базы данных тестовыми данными:
'python manage.py init_data'.
Она выполняется автоматически при старте Docker, чтобы сайт не был пустым.
Создает основные категории и реалистичное
оборудование лаборатории кафедры (платы STM32, одноплатники Raspberry Pi, осциллографы и т.д.).
"""

from django.core.management.base import BaseCommand
from equipment.models import Category, Equipment

class Command(BaseCommand):
    help = 'Инициализирует демонстрационные данные (категории и оборудование кафедры)'

    def handle(self, *args, **options):
        self.stdout.write("Проверка и инициализация демонстрационных данных...")

        # ------------------------------------------------------------------
        # 1. Создаем категории приборов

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
        # 2. Добавляем реальное оборудование лаборатории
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
