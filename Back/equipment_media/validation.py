import io
import warnings
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from django.conf import settings


class InvalidUpload(ValueError):
    pass


def validate_upload(upload, document=False):
    limit = settings.MEDIA_PDF_MAX_BYTES if document else settings.MEDIA_IMAGE_MAX_BYTES
    if not upload:
        raise InvalidUpload('Передайте файл в поле file.')
    if upload.size > limit:
        raise InvalidUpload(f'Размер файла превышает {limit // (1024 * 1024)} MiB.')
    data = upload.read(limit + 1)
    if not data or len(data) > limit:
        raise InvalidUpload('Пустой файл или превышен допустимый размер.')
    if document:
        if not data.startswith(b'%PDF-'):
            raise InvalidUpload('Разрешены только PDF-документы.')
        try:
            reader = PdfReader(io.BytesIO(data), strict=True)
            if reader.is_encrypted or not len(reader.pages):
                raise InvalidUpload('PDF должен содержать страницы и не быть зашифрованным.')
        except (PdfReadError, ValueError, KeyError, TypeError) as exc:
            raise InvalidUpload('Не удалось прочитать PDF-документ.') from exc
        return data, 'application/pdf', 'pdf'
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as picture:
                fmt = picture.format
                if fmt not in ('JPEG', 'PNG', 'WEBP'):
                    raise InvalidUpload('Разрешены изображения JPEG, PNG и WebP.')
                picture.verify()
            with Image.open(io.BytesIO(data)) as picture:
                picture.load()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError,
            Image.DecompressionBombWarning) as exc:
        raise InvalidUpload('Файл не является корректным изображением JPEG, PNG или WebP.') from exc
    mime, ext = {'JPEG': ('image/jpeg', 'jpg'), 'PNG': ('image/png', 'png'),
                 'WEBP': ('image/webp', 'webp')}[fmt]
    return data, mime, ext
