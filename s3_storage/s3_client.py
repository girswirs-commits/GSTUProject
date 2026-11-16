import os
import uuid
import mimetypes
import logging

logger = logging.getLogger(__name__)

# Параметры подключения к S3 / MinIO по умолчанию
DEFAULT_S3_ENDPOINT = os.getenv("S3_ENDPOINT_URL", "http://localhost:9000")
DEFAULT_S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY", "minioadmin")
DEFAULT_S3_SECRET_KEY = os.getenv("S3_SECRET_KEY", "minioadmin")
DEFAULT_S3_BUCKET = os.getenv("S3_BUCKET_NAME", "booking-media")
DEFAULT_S3_PUBLIC_URL = os.getenv("S3_PUBLIC_URL", "http://localhost:9000/booking-media")


class S3StorageService:
    """
    Сервисный слой для взаимодействия с S3-совместимым хранилищем (MinIO, AWS S3, Yandex Object Storage).
    
    Принцип работы со ссылками:
    1. При загрузке генерируется уникальный S3 Object Key:
       например: 'equipments/42/main_1a2b3c4d.jpg'
    2. Файл сохраняется в бакете S3.
    3. Метод возвращает:
       - file_key: сохраняется в БД для операций удаления/замены.
       - file_url: сохраняется в БД для отдачи фронтенду и прямого отображения.
    """

    def __init__(
        self,
        endpoint_url: str = DEFAULT_S3_ENDPOINT,
        access_key: str = DEFAULT_S3_ACCESS_KEY,
        secret_key: str = DEFAULT_S3_SECRET_KEY,
        bucket_name: str = DEFAULT_S3_BUCKET,
        public_url: str = DEFAULT_S3_PUBLIC_URL,
    ):
        self.endpoint_url = endpoint_url
        self.access_key = access_key
        self.secret_key = secret_key
        self.bucket_name = bucket_name
        self.public_url = public_url.rstrip("/")
        self._client = None

    def _get_client(self):
        """Ленивая инициализация клиента boto3."""
        if self._client is None:
            try:
                import boto3
                from botocore.client import Config

                self._client = boto3.client(
                    "s3",
                    endpoint_url=self.endpoint_url,
                    aws_access_key_id=self.access_key,
                    aws_secret_access_key=self.secret_key,
                    config=Config(signature_version="s3v4"),
                    region_name="us-east-1",
                )
                self.ensure_bucket_exists()
            except ImportError:
                logger.warning(
                    "Библиотека boto3 не установлена. Выполните 'pip install boto3' для боевой работы."
                )
                self._client = None
        return self._client

    def ensure_bucket_exists(self):
        """Автоматическое создание бакета при первом подключении, если он отсутствует."""
        if not self._client:
            return
        try:
            self._client.head_bucket(Bucket=self.bucket_name)
        except Exception:
            try:
                self._client.create_bucket(Bucket=self.bucket_name)
                import json
                policy = {
                    "Version": "2012-10-17",
                    "Statement": [{
                        "Effect": "Allow",
                        "Principal": "*",
                        "Action": ["s3:GetObject"],
                        "Resource": [f"arn:aws:s3:::{self.bucket_name}/*"]
                    }]
                }
                self._client.put_bucket_policy(Bucket=self.bucket_name, Policy=json.dumps(policy))
                logger.info(f"Бакет '{self.bucket_name}' автоматически создан и настроен как публичный.")
            except Exception as e:
                logger.warning(f"Не удалось настроить политику бакета: {e}")

    def upload_file(
        self,
        file_data,
        filename: str,
        path_prefix: str = "equipments",
        content_type: str = None,
    ) -> dict:
        """
        Загрузка файла в S3.
        
        :param file_data: bytes или файлоподобный объект (read())
        :param filename: оригинальное имя файла (напр. 'osc.jpg' или 'manual.pdf')
        :param path_prefix: папка в бакете (напр. 'equipments/1' или 'users/avatars')
        :param content_type: MIME-тип (если None, определяется автоматически)
        :return: dict с ключами {'file_key', 'file_url', 'file_size', 'content_type'}
        """
        # Извлекаем расширение
        _, ext = os.path.splitext(filename)
        ext = ext.lower()
        if not content_type:
            content_type, _ = mimetypes.guess_type(filename)
            content_type = content_type or "application/octet-stream"

        # Генерируем уникальный S3 Object Key
        unique_name = f"{uuid.uuid4().hex[:12]}{ext}"
        file_key = f"{path_prefix.strip('/')}/{unique_name}"

        # Получаем байты
        if hasattr(file_data, "read"):
            data_bytes = file_data.read()
        elif isinstance(file_data, bytes):
            data_bytes = file_data
        else:
            raise ValueError("Неподдерживаемый тип данных файла")

        file_size = len(data_bytes)
        client = self._get_client()

        if client:
            client.put_object(
                Bucket=self.bucket_name,
                Key=file_key,
                Body=data_bytes,
                ContentType=content_type,
            )
            logger.info(f"Файл успешно загружен в S3: {file_key}")
        else:
            logger.info(f"[MOCK/DEV] Файл симулированно сохранён в S3: {file_key}")

        file_url = f"{self.public_url}/{file_key}"

        return {
            "file_key": file_key,
            "file_url": file_url,
            "file_size": file_size,
            "content_type": content_type,
        }

    def delete_file(self, file_key: str) -> bool:
        """
        Удаление файла из S3 по его Object Key.
        
        :param file_key: ключ объекта (напр. 'equipments/1/gallery/abc.jpg')
        :return: True если удалено успешно
        """
        if not file_key:
            return False

        client = self._get_client()
        if client:
            try:
                client.delete_object(Bucket=self.bucket_name, Key=file_key)
                logger.info(f"Файл удалён из S3: {file_key}")
                return True
            except Exception as e:
                logger.error(f"Ошибка при удалении файла {file_key} из S3: {e}")
                return False
        else:
            logger.info(f"[MOCK/DEV] Симуляция удаления файла из S3: {file_key}")
            return True

    def generate_presigned_url(self, file_key: str, expires_in: int = 3600) -> str:
        """
        Генерация временной подписанной ссылки (для приватных бакетов/документов).
        
        :param file_key: ключ объекта
        :param expires_in: время жизни ссылки в секундах (по умолчанию 1 час)
        """
        client = self._get_client()
        if client:
            return client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket_name, "Key": file_key},
                ExpiresIn=expires_in,
            )
        return f"{self.public_url}/{file_key}?mock_token=signed"


# Синглтон сервиса для удобного импорта в проект
s3_storage = S3StorageService()
