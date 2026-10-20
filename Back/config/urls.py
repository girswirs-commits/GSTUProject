from django.contrib import admin
from django.urls import path, include
from equipment.views import catalog_view, request_equipment_view

urlpatterns = [
    path('admin/', admin.site.urls),
    path('oidc/', include('mozilla_django_oidc.urls')),
    path('', catalog_view, name='catalog'),
    path('request-equipment/', request_equipment_view, name='request_equipment'),
]