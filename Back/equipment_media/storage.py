"""Приватный S3: сервер выполняет запись, браузер получает короткоживущую ссылку."""
import boto3
from botocore.config import Config
from django.conf import settings


def client(public=False):
    return boto3.client(
        's3', endpoint_url=(settings.S3_PUBLIC_ENDPOINT_URL if public else settings.S3_ENDPOINT_URL),
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name=settings.S3_REGION,
        config=Config(signature_version='s3v4', s3={'addressing_style': 'path'},
                      connect_timeout=5, read_timeout=15, retries={'max_attempts': 2}),
    )


def url(key):
    if not key:
        return None
    return client(public=True).generate_presigned_url(
        'get_object', Params={'Bucket': settings.S3_BUCKET, 'Key': key},
        ExpiresIn=settings.S3_URL_TTL,
    )


def put(key, content, content_type):
    client().put_object(Bucket=settings.S3_BUCKET, Key=key, Body=content,
                        ContentType=content_type, ContentDisposition='inline')


def delete(key):
    client().delete_object(Bucket=settings.S3_BUCKET, Key=key)


def read(key):
    response = client().get_object(Bucket=settings.S3_BUCKET, Key=key)
    body = response['Body']
    try:
        return body.read()
    finally:
        body.close()
