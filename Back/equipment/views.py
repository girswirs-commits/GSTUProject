from django.shortcuts import render

# Create your views here.

from django.shortcuts import render, redirect
from django.contrib import messages
from .models import Equipment, Category, EquipmentRequest

def catalog_view(request):
    categories = Category.objects.all()
    equipment_list = Equipment.objects.all()
    return render(request, 'catalog.html', {
        'categories': categories,
        'equipment_list': equipment_list
    })

def request_equipment_view(request):
    if request.method == 'POST':
        title = request.POST.get('title')
        quantity = request.POST.get('quantity', 1)
        purpose = request.POST.get('purpose')
        full_name = request.POST.get('full_name')
        group_name = request.POST.get('group_name')

        if title and full_name and group_name:
            EquipmentRequest.objects.create(
                title=title,
                quantity=quantity,
                purpose=purpose,
                full_name=full_name,
                group_name=group_name
            )
            messages.success(request, 'Заявка на новое оборудование успешно отправлена!')
            return redirect('catalog')
        else:
            messages.error(request, 'Заполните все обязательные поля.')

    return render(request, 'request_equipment_form.html')