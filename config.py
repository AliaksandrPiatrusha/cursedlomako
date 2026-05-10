import os

class Config:
    SECRET_KEY = 'avzap-parts-secret-key-2024'
    # Убедись, что данные подключения верны
    SQLALCHEMY_DATABASE_URI = 'postgresql://postgres:Enatan2023@localhost/avzap'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_recycle': 300,
        'pool_pre_ping': True,
    }
    UPLOAD_FOLDER = os.path.join('static', 'uploads', 'products')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}