"""
Форма для загрузки CSV-файла со списком пользователей.
Здесь мы проверяем расширение файла (.csv) и следим,
чтобы файл не был слишком огромным (ограничение до 5 МБ).
"""

from django import forms


class CSVUploadForm(forms.Form):
    # Поле выбора файла на компьютере
    csv_file = forms.FileField(
        label='Файл пользователей в формате CSV',
        help_text='Поддерживаются файлы .csv в кодировке UTF-8 с разделителем запятая или точка с запятой.',
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': '.csv,text/csv'
        })
    )

    def clean_csv_file(self):
        """
        Проверка загруженного файла перед его обработкой.
        """
        uploaded_file = self.cleaned_data['csv_file']

        # Проверяем, что нам подсунули именно CSV
        if not uploaded_file.name.lower().endswith('.csv'):
            raise forms.ValidationError("Пожалуйста, загрузите файл с расширением .csv")

        # Ограничиваем размер файла (максимум 5 мегабайт, чтобы не перегружать сервер)
        if uploaded_file.size > 5 * 1024 * 1024:  # 5 MB
            raise forms.ValidationError("Размер файла не должен превышать 5 МБ")

        return uploaded_file
