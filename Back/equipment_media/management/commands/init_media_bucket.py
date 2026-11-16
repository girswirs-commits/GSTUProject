from botocore.exceptions import ClientError
from django.conf import settings
from django.core.management.base import BaseCommand
from equipment_media.storage import client


class Command(BaseCommand):
    help = 'Создать приватный S3-бакет, сохраняя существующие объекты.'

    def handle(self, **options):
        s3 = client()
        try:
            s3.head_bucket(Bucket=settings.S3_BUCKET)
        except ClientError as exc:
            if str(exc.response['Error']['Code']) not in ('404', 'NoSuchBucket', 'NotFound'):
                raise
            args = {'Bucket': settings.S3_BUCKET}
            if settings.S3_REGION != 'us-east-1':
                args['CreateBucketConfiguration'] = {'LocationConstraint': settings.S3_REGION}
            try:
                s3.create_bucket(**args)
            except ClientError as create_exc:
                if create_exc.response['Error']['Code'] != 'BucketAlreadyOwnedByYou':
                    raise
        self.stdout.write('S3 bucket ready.')
