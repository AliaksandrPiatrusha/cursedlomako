import os

class Config:
    # Используйте переменную окружения для секретного ключа в продакшене
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'avzap-parts-secret-key-2024'
    
    # Настройка базы данных
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'postgresql://postgres:Enatan2023@localhost/avzap'
    
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_recycle': 300,
        'pool_pre_ping': True,
    }
    
    # Папка для загрузки картинок
    UPLOAD_FOLDER = os.path.join('static', 'uploads', 'products')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}