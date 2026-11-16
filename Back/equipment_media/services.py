from . import storage
from .models import EquipmentImage, EquipmentDocument, EquipmentMediaState


def image_data(image, main_key=None):
    return {'id': image.pk, 'equipment_id': image.equipment_id,
            'image_url': storage.url(image.file_key), 'caption': image.caption or '',
            'order_num': image.order_num, 'file_size': image.file_size,
            'content_type': image.content_type, 'is_main': image.file_key == main_key}


def document_data(document):
    return {'id': document.pk, 'equipment_id': document.equipment_id,
            'title': document.title, 'file_url': storage.url(document.file_key),
            'file_size': document.file_size, 'content_type': document.content_type}


def catalog_media(equipment):
    """Поля для сериализации карточки; никогда не отдаёт сохранённый истёкший URL."""
    state = EquipmentMediaState.objects.get(pk=equipment.pk)
    return {'main_image_url': storage.url(state.main_image_key),
            'images': [image_data(i, state.main_image_key)
                       for i in EquipmentImage.objects.filter(equipment_id=equipment.pk)],
            'documents': [document_data(d)
                          for d in EquipmentDocument.objects.filter(equipment_id=equipment.pk)]}
