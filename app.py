from flask import Flask
from flask_login import LoginManager, current_user
from werkzeug.security import generate_password_hash
from flask_migrate import Migrate, upgrade
from flask_wtf.csrf import CSRFProtect
from config import Config
from models import db, User, CartItem, UserRole, Category, Manufacturer, Product
import os

# Импорт чертежей (Blueprints)
from routes.auth import auth_bp
from routes.main import main_bp
from routes.admin import admin_bp
from routes.cart import cart_bp

def create_initial_data():
    """Создает админа и категории, если их еще нет"""
    try:
        if User.query.first():
            return

        print("🔄 База данных пуста. Создание начальных данных...")
        
        admin = User(
            username='admin',
            email='admin@avzap.ru',
            password=generate_password_hash('admin123'),
            first_name='Администратор',
            last_name='Системы',
            role=UserRole.ADMIN
        )
        db.session.add(admin)
        
        cat1 = Category(name='Двигатель', description='Запчасти для двигателя')
        cat2 = Category(name='Фильтры', description='Масляные и воздушные фильтры')
        db.session.add_all([cat1, cat2])
        
        manuf = Manufacturer(name='Bosch', country='Германия')
        db.session.add(manuf)
        
        db.session.commit()
        print("✅ Начальные данные успешно созданы.")
    except Exception as e:
        db.session.rollback()
        print(f"⚠️ Ошибка инициализации: {e}")

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    
    # Инициализируем миграции и CSRF-защиту
    migrate = Migrate(app, db)
    csrf = CSRFProtect(app)

    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Пожалуйста, войдите для доступа.'

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(cart_bp)

    @app.context_processor
    def utility_processor():
        def format_price(price):
            if price is None: return "0.00"
            try:
                return "{:,.2f}".format(float(price)).replace(',', ' ')
            except:
                return "0.00"
        
        def get_cart_count():
            if current_user.is_authenticated:
                try:
                    return CartItem.query.filter_by(user_id=current_user.id).count()
                except:
                    return 0
            return 0
        
        def is_admin():
            return current_user.is_authenticated and current_user.role == UserRole.ADMIN

        def get_image_url(image_url):
            if not image_url: return '/static/images/placeholder.png'
            if image_url.startswith(('http://', 'https://')): return image_url
            if image_url.startswith('/static/'): return image_url
            if image_url.startswith('uploads/'): return f'/static/{image_url}'
            return '/static/images/placeholder.png'
        
        return dict(
            format_price=format_price,
            get_cart_count=get_cart_count,
            is_admin=is_admin,
            get_image_url=get_image_url,
            UserRole=UserRole
        )

    return app

if __name__ == '__main__':
    app = create_app()
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    with app.app_context():
        # Вместо drop_all используем безопасный апгрейд миграций
        try:
            upgrade()
        except:
            # Если папки миграций нет, просто создаем таблицы
            db.create_all()
        
        create_initial_data()
    
    app.run(debug=True, host='0.0.0.0', port=5000)