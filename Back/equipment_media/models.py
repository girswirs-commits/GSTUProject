from django.db import models


class EquipmentMediaState(models.Model):
    """Отображение полей SQL 07 без изменения бизнес-модели Equipment."""
    id = models.BigAutoField(primary_key=True)
    main_image_url = models.TextField(null=True)
    main_image_key = models.CharField(max_length=512, null=True)

    class Meta:
        managed = False
        db_table = 'app"."equipments'


class EquipmentImage(models.Model):
    equipment = models.ForeignKey('equipment.Equipment', on_delete=models.RESTRICT,
                                  related_name='media_images')
    image_url = models.TextField()
    file_key = models.CharField(max_length=512)
    caption = models.CharField(max_length=255, null=True, blank=True)
    order_num = models.IntegerField(default=0)
    file_size = models.IntegerField(null=True)
    content_type = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'app"."equipment_images'
        ordering = ['order_num', 'id']


class EquipmentDocument(models.Model):
    equipment = models.ForeignKey('equipment.Equipment', on_delete=models.RESTRICT,
                                  related_name='media_documents')
    title = models.CharField(max_length=255)
    file_url = models.TextField()
    file_key = models.CharField(max_length=512)
    file_size = models.IntegerField(null=True)
    content_type = models.CharField(max_length=100, default='application/pdf')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'app"."equipment_documents'
        ordering = ['id']
