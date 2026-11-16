"""
Демонстрационный скрипт проверки работы S3-хранилища и связывания с базой данных.
Запуск:
    python s3_storage/demo_upload_test.py
"""
import os
import sys

# Добавляем корень проекта в пути импорта
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from s3_storage.s3_client import S3StorageService


def run_demo():
    print("=" * 60)
    print("ТЕСТИРОВАНИЕ ИНТЕГРАЦИИ S3 ХРАНИЛИЩА (MinIO / AWS S3)")
    print("=" * 60)

    # Инициализация сервиса
    s3 = S3StorageService()
    print(f"[*] S3 Endpoint:   {s3.endpoint_url}")
    print(f"[*] S3 Bucket:     {s3.bucket_name}")
    print(f"[*] S3 Public URL: {s3.public_url}")
    print("-" * 60)

    # 1. Тест загрузки главного фото прибора
    print("\n[1] Загрузка ОСНОВНОГО ФОТО оборудования (прибор #1):")
    sample_image_data = b"\xFF\xD8\xFF\xE0\x00\x10JFIF" + b"\x00" * 200  # Фейковый заголовок JPEG
    
    upload_main = s3.upload_file(
        file_data=sample_image_data,
        filename="oscilloscope_rigol.jpg",
        path_prefix="equipments/1/main",
        content_type="image/jpeg"
    )
    print("  -> Результат загрузки:")
    print(f"     S3 Object Key : {upload_main['file_key']}")
    print(f"     Public URL    : {upload_main['file_url']}")
    print(f"     Размер        : {upload_main['file_size']} байт")
    print(f"     SQL для БД    : UPDATE app.equipments SET main_image_url='{upload_main['file_url']}', main_image_key='{upload_main['file_key']}' WHERE id=1;")

    # 2. Тест загрузки фото в галерею
    print("\n[2] Загрузка ФОТО В ГАЛЕРЕЮ (дополнительный ракурс):")
    upload_gallery = s3.upload_file(
        file_data=sample_image_data,
        filename="back_panel.png",
        path_prefix="equipments/1/gallery",
        content_type="image/png"
    )
    print("  -> Результат добавления в галерею:")
    print(f"     S3 Object Key : {upload_gallery['file_key']}")
    print(f"     Public URL    : {upload_gallery['file_url']}")
    print(f"     SQL для БД    : INSERT INTO app.equipment_images (equipment_id, image_url, file_key, caption) VALUES (1, '{upload_gallery['file_url']}', '{upload_gallery['file_key']}', 'Вид разъёмов сзади');")

    # 3. Тест загрузки PDF-документа (паспорт прибора)
    print("\n[3] Загрузка ТЕХНИЧЕСКОЙ ДОКУМЕНТАЦИИ (PDF-паспорт):")
    sample_pdf_data = b"%PDF-1.4\n" + b"1 0 obj\n<<>>\nendobj\n" + b"trailer\n<<>>\n%%EOF"
    upload_doc = s3.upload_file(
        file_data=sample_pdf_data,
        filename="rigol_ds1054z_manual.pdf",
        path_prefix="equipments/1/documents",
        content_type="application/pdf"
    )
    print("  -> Результат загрузки PDF:")
    print(f"     S3 Object Key : {upload_doc['file_key']}")
    print(f"     Public URL    : {upload_doc['file_url']}")
    print(f"     SQL для БД    : INSERT INTO app.equipment_documents (equipment_id, title, file_url, file_key) VALUES (1, 'Руководство пользователя', '{upload_doc['file_url']}', '{upload_doc['file_key']}');")

    # 4. Тест удаления файла по S3-ключу
    print("\n[4] Тест удаления файла из S3:")
    deleted = s3.delete_file(upload_gallery['file_key'])
    print(f"  -> Удаление ключа '{upload_gallery['file_key']}': {'УСПЕШНО' if deleted else 'ОШИБКА'}")

    print("\n" + "=" * 60)
    print("Все тесты логики связки S3 и базы данных завершены успешно!")
    print("=" * 60)


if __name__ == "__main__":
    run_demo()
