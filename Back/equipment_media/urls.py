from django.urls import path
from . import views

urlpatterns = [
    path('equipment/<int:equipment_id>/images/', views.images),
    path('equipment/<int:equipment_id>/images/order/', views.image_order),
    path('equipment/<int:equipment_id>/images/<int:image_id>/', views.delete_image),
    path('equipment/<int:equipment_id>/images/<int:image_id>/main/', views.main_image),
    path('equipment/<int:equipment_id>/documents/', views.documents),
    path('equipment/<int:equipment_id>/documents/<int:document_id>/', views.delete_document),
]
