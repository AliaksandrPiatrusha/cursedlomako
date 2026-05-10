import os
import uuid
import random
import string
from werkzeug.utils import secure_filename
from datetime import datetime
from config import Config

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS

def save_uploaded_file(file):
    """Сохраняет файл в папку, указанную в Config"""
    if not file or file.filename == '':
        return None
    
    if not allowed_file(file.filename):
        return None
    
    filename = secure_filename(file.filename)
    unique_filename = f"{uuid.uuid4().hex[:10]}_{filename}"
    
    # Создаем папку, если её нет
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    
    file_path = os.path.join(Config.UPLOAD_FOLDER, unique_filename)
    file.save(file_path)
    
    return f"uploads/products/{unique_filename}"

def generate_order_number():
    """Генерация уникального номера заказа AVZAP"""
    timestamp = datetime.now().strftime("%Y%m%d")
    random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"AVZ{timestamp}{random_str}"