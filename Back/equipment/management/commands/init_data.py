"""
Команда первоначального заполнения базы данных демонстрационными данными:
'python manage.py init_data'.
Создает основные категории, штучное оборудование и партии методичек кафедры
согласно схеме app Liquibase (app.categories, app.equipments, app.inventory_batches).
"""

from django.core.management.base import BaseCommand
from equipment.models import Category, Equipment, InventoryBatch


class Command(BaseCommand):
    help = 'Инициализирует демонстрационные данные (категории, оборудование и методички)'

    def handle(self, *args, **options):
        self.stdout.write("Проверка и инициализация демонстрационных данных...")

        # 1. Категории фонда кафедры
        categories_names = [
            'Микроконтроллеры и платы',
            'Одноплатные компьютеры',
            'Измерительные приборы',
            'Сенсоры и датчики',
            'Сетевое оборудование',
            'Методические руководства',
        ]
        cats = {}
        for name in categories_names:
            cat, _ = Category.objects.get_or_create(name=name)
            cats[name] = cat

        # 2. Штучное оборудование кафедры (app.equipments)
        equipment_items = [
            ('Отладочная плата STM32 Nucleo-F446RE', 'MC-STM32-01', 'Микроконтроллеры и платы', 'available', 'ok'),
            ('Плата ESP32-WROOM-32 DevKit v1', 'MC-ESP32-02', 'Микроконтроллеры и платы', 'available', 'ok'),
            ('Одноплатный компьютер Raspberry Pi 5 8GB', 'SBC-RPI5-01', 'Одноплатные компьютеры', 'available', 'ok'),
            ('Компьютер для ИИ NVIDIA Jetson Nano 4GB', 'SBC-JET-01', 'Одноплатные компьютеры', 'available', 'ok'),
            ('Цифровой осциллограф Rigol DS1054Z', 'INS-RIG-01', 'Измерительные приборы', 'available', 'ok'),
            ('Лабораторный блок питания Korad KA3005D', 'INS-KOR-02', 'Измерительные приборы', 'available', 'ok'),
            ('Паяльная станция Hakko FX-888D', 'INS-HAK-03', 'Измерительные приборы', 'available', 'ok'),
            ('Набор датчиков Waveshare Sensor Kit (13 шт)', 'SEN-KIT-01', 'Сенсоры и датчики', 'available', 'ok'),
            ('Маршрутизатор MikroTik hEX S (RB760iGS)', 'NET-MIK-01', 'Сетевое оборудование', 'available', 'ok'),
            ('Управляемый коммутатор Cisco Catalyst 2960-X', 'NET-CIS-02', 'Сетевое оборудование', 'available', 'ok'),
            ('Лабораторный генератор сигналов Rigol DG1022Z', 'INS-GEN-OLD', 'Измерительные приборы', 'blacklist', 'broken'),
            ('Цифровой мультиметр Uni-T UT61E', 'INS-UNI-LOST', 'Измерительные приборы', 'blacklist', 'lost'),
        ]

        eq_created = 0
        for name, serial, cat_name, status, condition in equipment_items:
            cat = cats.get(cat_name)
            obj, created = Equipment.objects.get_or_create(
                serial_num=serial,
                defaults={
                    'name': name,
                    'category': cat,
                    'status': status,
                    'condition': condition,
                }
            )
            if created:
                eq_created += 1

        # 3. Партии методичек и пособий (app.inventory_batches)
        batches_items = [
            ('Методические указания к лабораторным работам по курсу МПС', 'Методические руководства', 25, 25),
            ('Практикум по архитектуре сетей Cisco и MikroTik', 'Методические руководства', 20, 20),
            ('Лабораторный практикум по одноплатным ЭВМ и ROS', 'Методические руководства', 15, 15),
        ]

        batch_created = 0
        for name, cat_name, total_qty, avail_qty in batches_items:
            cat = cats.get(cat_name)
            obj, created = InventoryBatch.objects.get_or_create(
                name=name,
                defaults={
                    'category': cat,
                    'total_quantity': total_qty,
                    'available_quantity': avail_qty,
                }
            )
            if created:
                batch_created += 1

        self.stdout.write(self.style.SUCCESS(
            f"✓ Демонстрационные данные готовы. Добавлено оборудования: {eq_created}, партий методичек: {batch_created}."
        ))
