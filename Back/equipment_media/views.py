import json
import logging
from functools import wraps
from uuid import uuid4
from botocore.exceptions import BotoCoreError, ClientError
from django.db import transaction
from django.http import JsonResponse, HttpResponse
from equipment.models import Equipment
from . import storage
from .models import EquipmentImage, EquipmentDocument, EquipmentMediaState
from .services import image_data, document_data
from .validation import validate_upload, InvalidUpload

logger = logging.getLogger(__name__)


def endpoint(methods):
    def decorate(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.method not in methods:
                response = JsonResponse({'error': 'Method not allowed'}, status=405)
                response['Allow'] = ', '.join(methods)
                return response
            if request.method != 'GET':
                if not request.user.is_authenticated:
                    return JsonResponse({'error': 'Unauthorized', 'detail': 'Требуется вход.'}, status=401)
                if request.user.role != 'admin':
                    return JsonResponse({'error': 'Forbidden', 'detail': 'Требуется роль admin.'}, status=403)
            try:
                return view(request, *args, **kwargs)
            except (Equipment.DoesNotExist, EquipmentImage.DoesNotExist,
                    EquipmentDocument.DoesNotExist, EquipmentMediaState.DoesNotExist):
                return JsonResponse({'error': 'Not found'}, status=404)
            except (InvalidUpload, ValueError, TypeError, json.JSONDecodeError) as exc:
                return JsonResponse({'error': 'Bad request', 'detail': str(exc)}, status=400)
            except (BotoCoreError, ClientError):
                logger.exception('S3 operation failed')
                return JsonResponse({'error': 'Storage unavailable',
                                     'detail': 'Хранилище временно недоступно. Повторите операцию.'}, status=503)
        return wrapped
    return decorate


def text_field(request, field, default=''):
    value = request.POST.get(field, default).strip()
    if len(value) > 255:
        raise InvalidUpload(f'Поле {field}: не более 255 символов.')
    return value


@endpoint(['GET', 'POST'])
def images(request, equipment_id):
    Equipment.objects.get(pk=equipment_id)
    if request.method == 'GET':
        state = EquipmentMediaState.objects.get(pk=equipment_id)
        return JsonResponse([image_data(i, state.main_image_key) for i in
                             EquipmentImage.objects.filter(equipment_id=equipment_id)], safe=False)
    content, mime, extension = validate_upload(request.FILES.get('file'))
    caption = text_field(request, 'caption')
    key = f'equipments/{equipment_id}/images/{uuid4().hex}.{extension}'
    uploaded = False
    try:
        with transaction.atomic():
            state = EquipmentMediaState.objects.select_for_update().get(pk=equipment_id)
            storage.put(key, content, mime)
            uploaded = True
            image = EquipmentImage.objects.create(
                equipment_id=equipment_id, file_key=key, image_url='', caption=caption,
                file_size=len(content), content_type=mime,
                order_num=EquipmentImage.objects.filter(equipment_id=equipment_id).count())
            if not state.main_image_key:
                state.main_image_key = key
                state.main_image_url = ''
                state.save(update_fields=['main_image_key', 'main_image_url'])
            result = image_data(image, state.main_image_key)
    except Exception:
        if uploaded:
            try:
                storage.delete(key)
            except (BotoCoreError, ClientError):
                logger.exception('Failed to clean up unattached image')
        raise
    return JsonResponse(result, status=201)


@endpoint(['POST'])
def main_image(request, equipment_id, image_id):
    with transaction.atomic():
        state = EquipmentMediaState.objects.select_for_update().get(pk=equipment_id)
        image = EquipmentImage.objects.get(pk=image_id, equipment_id=equipment_id)
        state.main_image_key = image.file_key
        state.main_image_url = ''
        state.save(update_fields=['main_image_key', 'main_image_url'])
        return JsonResponse(image_data(image, state.main_image_key))


@endpoint(['POST'])
def image_order(request, equipment_id):
    payload = json.loads(request.body)
    ids = payload.get('image_ids') if isinstance(payload, dict) else None
    if not isinstance(ids, list) or any(type(i) is not int for i in ids) or len(set(ids)) != len(ids):
        raise InvalidUpload('Передайте image_ids - список уникальных ID изображений.')
    with transaction.atomic():
        state = EquipmentMediaState.objects.select_for_update().get(pk=equipment_id)
        items = {i.pk: i for i in EquipmentImage.objects.filter(equipment_id=equipment_id)}
        if set(ids) != set(items):
            raise InvalidUpload('Список image_ids должен содержать все фотографии прибора.')
        for order, image_id in enumerate(ids):
            items[image_id].order_num = order
        EquipmentImage.objects.bulk_update(items.values(), ['order_num'])
        return JsonResponse([image_data(items[i], state.main_image_key) for i in ids], safe=False)


@endpoint(['GET', 'POST'])
def documents(request, equipment_id):
    Equipment.objects.get(pk=equipment_id)
    if request.method == 'GET':
        return JsonResponse([document_data(d) for d in
                             EquipmentDocument.objects.filter(equipment_id=equipment_id)], safe=False)
    upload = request.FILES.get('file')
    content, mime, extension = validate_upload(upload, document=True)
    title = text_field(request, 'title', upload.name) or 'Документ'
    key = f'equipments/{equipment_id}/documents/{uuid4().hex}.{extension}'
    uploaded = False
    try:
        with transaction.atomic():
            EquipmentMediaState.objects.select_for_update().get(pk=equipment_id)
            storage.put(key, content, mime)
            uploaded = True
            document = EquipmentDocument.objects.create(
                equipment_id=equipment_id, title=title, file_key=key, file_url='',
                file_size=len(content), content_type=mime)
            result = document_data(document)
    except Exception:
        if uploaded:
            try:
                storage.delete(key)
            except (BotoCoreError, ClientError):
                logger.exception('Failed to clean up unattached document')
        raise
    return JsonResponse(result, status=201)


def remove_file(equipment_id, file_id, document=False):
    """Блокировка прибора сериализует смену основного фото и удаление.

    Объект сохраняется в памяти до commit: при сбое БД можно восстановить его в S3.
    При сбое S3 транзакция откатывается, клиент получает 503.
    """
    deleted = False
    key = None
    try:
        with transaction.atomic():
            state = EquipmentMediaState.objects.select_for_update().get(pk=equipment_id)
            model = EquipmentDocument if document else EquipmentImage
            obj = model.objects.get(pk=file_id, equipment_id=equipment_id)
            key, mime = obj.file_key, obj.content_type
            backup = storage.read(key)
            if not document and state.main_image_key == key:
                replacement = EquipmentImage.objects.filter(equipment_id=equipment_id).exclude(pk=file_id).first()
                state.main_image_key = replacement.file_key if replacement else None
                state.main_image_url = '' if replacement else None
                state.save(update_fields=['main_image_key', 'main_image_url'])
            obj.delete()
            deleted = True
            storage.delete(key)
    except Exception:
        if deleted:
            try:
                storage.put(key, backup, mime)
            except (BotoCoreError, ClientError):
                logger.exception('Failed to restore media after database rollback')
        raise
    return HttpResponse(status=204)


@endpoint(['DELETE'])
def delete_image(request, equipment_id, image_id):
    return remove_file(equipment_id, image_id)


@endpoint(['DELETE'])
def delete_document(request, equipment_id, document_id):
    return remove_file(equipment_id, document_id, document=True)
