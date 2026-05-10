from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_from_directory
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
import os
import random
import string
import enum
from sqlalchemy import text, exc
import uuid

app = Flask(__name__)
# Ребрендинг ключа и базы данных
app.config['SECRET_KEY'] = 'avzap-parts-secret-key-2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:Enatan2023@localhost/avzap'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_recycle': 300,
    'pool_pre_ping': True,
}

app.config['UPLOAD_FOLDER'] = 'static/uploads/products'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('static/uploads/products', exist_ok=True)
os.makedirs('static/images', exist_ok=True)

db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Пожалуйста, войдите для доступа к этой странице.'
login_manager.login_message_category = 'info'

class UserRole(enum.Enum):
    ADMIN = 'admin'
    MANAGER = 'manager'
    CUSTOMER = 'customer'
    GUEST = 'guest'

class OrderStatus(enum.Enum):
    PENDING = 'pending'
    PROCESSING = 'processing'
    SHIPPED = 'shipped'
    DELIVERED = 'delivered'
    CANCELLED = 'cancelled'

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password = db.Column(db.String(200), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    phone = db.Column(db.String(20))
    role = db.Column(db.Enum(UserRole), default=UserRole.CUSTOMER, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Связи
    cart_items = db.relationship('CartItem', backref='user', lazy=True, cascade='all, delete-orphan')
    orders = db.relationship('Order', backref='user', lazy=True)
    addresses = db.relationship('Address', backref='user', lazy=True, cascade='all, delete-orphan')
    notifications = db.relationship('Notification', backref='user', lazy=True, cascade='all, delete-orphan')
    
    __table_args__ = (
        db.CheckConstraint('length(username) >= 3', name='username_min_length'),
        db.CheckConstraint('length(password) >= 6', name='password_min_length'),
    )
    
    def is_admin(self):
        return self.role == UserRole.ADMIN

class Address(db.Model):
    __tablename__ = 'addresses'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(50), nullable=False)
    country = db.Column(db.String(50), nullable=False, default='Беларусь')
    city = db.Column(db.String(50), nullable=False)
    street = db.Column(db.String(100), nullable=False)
    building = db.Column(db.String(20), nullable=False)
    apartment = db.Column(db.String(20))
    postal_code = db.Column(db.String(20))
    is_primary = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        db.CheckConstraint('length(city) >= 2', name='city_min_length'),
        db.CheckConstraint('length(street) >= 2', name='street_min_length'),
    )

class Category(db.Model):
    __tablename__ = 'categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False, index=True)
    description = db.Column(db.Text)
    parent_id = db.Column(db.Integer, db.ForeignKey('categories.id'))
    image_url = db.Column(db.String(300))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    children = db.relationship('Category', backref=db.backref('parent', remote_side=[id]), lazy=True)
    products = db.relationship('Product', backref='category', lazy=True)
    
    __table_args__ = (
        db.CheckConstraint('length(name) >= 2', name='category_name_min_length'),
    )

class Manufacturer(db.Model):
    __tablename__ = 'manufacturers'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False, index=True)
    description = db.Column(db.Text)
    country = db.Column(db.String(50))
    website = db.Column(db.String(200))
    logo_url = db.Column(db.String(300))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    products = db.relationship('Product', backref='manufacturer', lazy=True)

class Product(db.Model):
    __tablename__ = 'products'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, index=True)
    description = db.Column(db.Text)
    short_description = db.Column(db.String(300))
    price = db.Column(db.Numeric(10, 2), nullable=False)
    cost_price = db.Column(db.Numeric(10, 2))
    stock = db.Column(db.Integer, nullable=False, default=0)
    min_stock = db.Column(db.Integer, default=5)
    image_url = db.Column(db.String(300))
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=False)
    manufacturer_id = db.Column(db.Integer, db.ForeignKey('manufacturers.id'))
    part_number = db.Column(db.String(100), unique=True, nullable=False, index=True)
    weight = db.Column(db.Numeric(8, 2))
    dimensions = db.Column(db.String(50))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    cart_items = db.relationship('CartItem', backref='product', lazy=True, cascade='all, delete-orphan')
    order_items = db.relationship('OrderItem', backref='product', lazy=True)
    
    __table_args__ = (
        db.CheckConstraint('price >= 0', name='price_positive'),
        db.CheckConstraint('stock >= 0', name='stock_positive'),
        db.CheckConstraint('cost_price >= 0', name='cost_price_positive'),
        db.CheckConstraint('weight >= 0', name='weight_positive'),
    )

class CartItem(db.Model):
    __tablename__ = 'cart_items'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    added_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (
        db.CheckConstraint('quantity > 0', name='quantity_positive'),
        db.UniqueConstraint('user_id', 'product_id', name='unique_user_product_cart'),
    )

class Order(db.Model):
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(20), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    status = db.Column(db.Enum(OrderStatus), default=OrderStatus.PENDING, nullable=False)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    shipping_address_id = db.Column(db.Integer, db.ForeignKey('addresses.id'))
    billing_address_id = db.Column(db.Integer, db.ForeignKey('addresses.id'))
    notes = db.Column(db.Text)
    tracking_number = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    shipping_address = db.relationship('Address', foreign_keys=[shipping_address_id])
    billing_address = db.relationship('Address', foreign_keys=[billing_address_id])
    items = db.relationship('OrderItem', backref='order', lazy=True, cascade='all, delete-orphan')
    notifications = db.relationship('Notification', backref='order', lazy=True, cascade='all, delete-orphan')
    
    __table_args__ = (
        db.CheckConstraint('total_amount >= 0', name='total_amount_positive'),
    )

class OrderItem(db.Model):
    __tablename__ = 'order_items'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    total_price = db.Column(db.Numeric(10, 2), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        db.CheckConstraint('quantity > 0', name='order_quantity_positive'),
        db.CheckConstraint('unit_price >= 0', name='unit_price_positive'),
        db.CheckConstraint('total_price >= 0', name='total_price_positive'),
        db.UniqueConstraint('order_id', 'product_id', name='unique_order_product'),
    )

class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    notification_type = db.Column(db.String(50), nullable=False)  # cancel_request, status_change, order_cancelled
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        db.CheckConstraint('length(message) >= 1', name='message_min_length'),
    )

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_uploaded_file(file):
    """Сохраняет загруженный файл и возвращает путь для сохранения в БД"""
    if not file or file.filename == '':
        return None
    
    if not allowed_file(file.filename):
        return None
    
    filename = secure_filename(file.filename)
    unique_filename = f"{uuid.uuid4().hex[:10]}_{filename}"
    
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
    file.save(file_path)
    
    return f"uploads/products/{unique_filename}"

def generate_order_number():
    """Генерация уникального номера заказа AVZAP"""
    timestamp = datetime.now().strftime("%Y%m%d")
    random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"AVZ{timestamp}{random_str}"

def safe_db_operation(func):
    """Декоратор для безопасных операций с БД"""
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except exc.SQLAlchemyError as e:
            db.session.rollback()
            print(f"⚠️ Ошибка БД в {func.__name__}: {e}")
            return None
        except Exception as e:
            print(f"⚠️ Ошибка в {func.__name__}: {e}")
            return None
    return wrapper

def create_tables_safe():
    """Безопасное создание таблиц"""
    try:
        print("🔄 Создание таблиц...")
        db.create_all()
        print("✅ Таблицы созданы")
        return True
    except Exception as e:
        print(f"❌ Ошибка при создании таблиц: {e}")
        return False

def create_initial_data_safe():
    """Безопасное создание начальных данных для AVZAP"""
    try:
        print("🔄 Создание начальных данных...")
        
        db.session.rollback()
        
        if User.query.first():
            print("⚠️ Данные уже существуют, пропускаем создание")
            return True
        
        # Создаем пользователей
        admin_user = User(
            username='admin',
            email='admin@avzap.ru',
            password=generate_password_hash('admin123'),
            first_name='Администратор',
            last_name='Системы',
            role=UserRole.ADMIN
        )
        db.session.add(admin_user)
        
        test_user = User(
            username='user',
            email='user@avzap.ru',
            password=generate_password_hash('user123'),
            first_name='Тестовый',
            last_name='Пользователь',
            role=UserRole.CUSTOMER
        )
        db.session.add(test_user)
        
        manager_user = User(
            username='manager',
            email='manager@avzap.ru',
            password=generate_password_hash('manager123'),
            first_name='Менеджер',
            last_name='Отдела',
            role=UserRole.MANAGER
        )
        db.session.add(manager_user)
        
        db.session.commit()
        print("✅ Пользователи созданы")
        
        # Создаем производителей
        manufacturers = [
            Manufacturer(name='Bosch', description='Немецкий производитель автокомпонентов', country='Германия'),
            Manufacturer(name='Denso', description='Японская компания по производству комплектующих', country='Япония'),
            Manufacturer(name='Brembo', description='Мировой лидер в производстве тормозных систем', country='Италия'),
        ]
        db.session.add_all(manufacturers)
        db.session.commit()
        print("✅ Производители созданы")
        
        # Создаем категории
        categories = [
            Category(name='Двигатель', description='Запчасти для двигателя'),
            Category(name='Тормозная система', description='Элементы тормозной системы'),
            Category(name='Фильтры', description='Масляные, воздушные и салонные фильтры'),
        ]
        db.session.add_all(categories)
        db.session.commit()
        print("✅ Категории созданы")
        
        # Создаем товары
        engine_category = Category.query.filter_by(name='Двигатель').first()
        bosch_manufacturer = Manufacturer.query.filter_by(name='Bosch').first()
        
        products = [
            Product(
                name='Фильтр масляный Bosch',
                description='Универсальный масляный фильтр для современных ДВС.',
                price=1250.00,
                cost_price=850.00,
                stock=45,
                category_id=engine_category.id,
                manufacturer_id=bosch_manufacturer.id,
                part_number='AVZ-FM-001',
                weight=0.5,
                image_url='uploads/products/default_filter.jpg'
            ),
            Product(
                name='Свеча зажигания Bosch Platinum',
                description='Свеча зажигания с платиновым электродом для стабильной работы.',
                price=850.00,
                cost_price=550.00,
                stock=120,
                category_id=engine_category.id,
                manufacturer_id=bosch_manufacturer.id,
                part_number='AVZ-SP-002',
                weight=0.1,
            ),
        ]
        db.session.add_all(products)
        db.session.commit()
        print("✅ Товары созданы")
        
   
        print("\n🔑 Тестовые аккаунты:")
        print("Администратор: admin / admin123")
        print("Пользователь: user / user123") 
        
        return True
        
    except Exception as e:
        print(f"❌ Ошибка при создании начальных данных: {e}")
        import traceback
        traceback.print_exc()
        db.session.rollback()
        return False

# МАРШРУТЫ

@app.route('/')
def index():
    try:
        category_id = request.args.get('category_id', type=int)
        sort_by = request.args.get('sort_by', 'name')
        search = request.args.get('search', '')
        
        query = Product.query.filter_by(is_active=True)
        
        if category_id:
            query = query.filter_by(category_id=category_id)
        
        if search:
            query = query.filter(Product.name.ilike(f'%{search}%'))
        
        if sort_by == 'price_asc':
            query = query.order_by(Product.price.asc())
        elif sort_by == 'price_desc':
            query = query.order_by(Product.price.desc())
        elif sort_by == 'name':
            query = query.order_by(Product.name.asc())
        elif sort_by == 'newest':
            query = query.order_by(Product.created_at.desc())
        elif sort_by == 'popular':
            query = query.order_by(Product.id.desc())
        
        products = query.all() or []
        categories = Category.query.filter_by(is_active=True).all() or []
        
        return render_template('index.html', 
                             products=products, 
                             categories=categories,
                             current_category=category_id,
                             sort_by=sort_by,
                             search=search)
    except Exception as e:
        flash('Ошибка при загрузке товаров', 'danger')
        return render_template('index.html', products=[], categories=[])

@app.route('/product/<int:product_id>')
def product_detail(product_id):
    try:
        product = Product.query.get_or_404(product_id)
        return render_template('product.html', product=product)
    except:
        flash('Товар не найден', 'danger')
        return redirect(url_for('index'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        try:
            username = request.form['username']
            email = request.form['email']
            password = request.form['password']
            confirm_password = request.form['confirm_password']
            first_name = request.form.get('first_name', '')
            last_name = request.form.get('last_name', '')
            
            errors = []
            
            if len(username) < 3 or len(username) > 80:
                errors.append('Имя пользователя должно быть от 3 до 80 символов')
                
            if len(password) < 6:
                errors.append('Пароль должен содержать минимум 6 символов')
                
            if password != confirm_password:
                errors.append('Пароли не совпадают')
            
            if User.query.filter_by(username=username).first():
                errors.append('Имя пользователя уже занято')
            
            if User.query.filter_by(email=email).first():
                errors.append('Email уже зарегистрирован')
                
            if errors:
                for error in errors:
                    flash(error, 'danger')
                return redirect(url_for('register'))
            
            hashed_password = generate_password_hash(password)
            user = User(
                username=username, 
                email=email, 
                password=hashed_password,
                first_name=first_name,
                last_name=last_name,
                role=UserRole.CUSTOMER
            )
            
            db.session.add(user)
            db.session.commit()
            
            login_user(user)
            flash(f'Регистрация успешна! Добро пожаловать, {username}!', 'success')
            return redirect(url_for('index'))
        except Exception as e:
            flash('Ошибка при регистрации', 'danger')
            db.session.rollback()
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        try:
            username = request.form['username']
            password = request.form['password']
            user = User.query.filter_by(username=username).first()
            
            if user and check_password_hash(user.password, password) and user.is_active:
                login_user(user, remember=True)
                next_page = request.args.get('next')
                
                if user.role == UserRole.ADMIN:
                    flash(f'Добро пожаловать, администратор {username}!', 'success')
                    return redirect(next_page or url_for('admin'))
                else:
                    flash(f'Добро пожаловать, {username}!', 'success')
                    return redirect(next_page or url_for('index'))
            else:
                flash('Неверное имя пользователя или пароль', 'danger')
        except Exception as e:
            flash('Ошибка при входе', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    username = current_user.username
    logout_user()
    flash(f'Вы успешно вышли из системы. До свидания, {username}!', 'info')
    return redirect(url_for('index'))

@app.route('/add_to_cart/<int:product_id>')
@login_required
def add_to_cart(product_id):
    try:
        product = Product.query.get_or_404(product_id)
        
        if product.stock <= 0:
            flash('Этот товар временно отсутствует на складе', 'warning')
            return redirect(request.referrer or url_for('index'))
        
        cart_item = CartItem.query.filter_by(
            user_id=current_user.id, 
            product_id=product_id
        ).first()
        
        if cart_item:
            if cart_item.quantity >= product.stock:
                flash('Нельзя добавить больше товара, чем есть в наличии', 'warning')
                return redirect(request.referrer or url_for('index'))
            cart_item.quantity += 1
        else:
            cart_item = CartItem(
                user_id=current_user.id, 
                product_id=product_id,
                quantity=1
            )
            db.session.add(cart_item)
        
        db.session.commit()
        flash(f'"{product.name}" добавлен в корзину! 🛒', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash('Произошла ошибка при добавлении товара в корзину', 'danger')
    
    return redirect(request.referrer or url_for('index'))

@app.route('/cart')
@login_required
def cart():
    try:
        cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
        total = sum(float(item.product.price) * item.quantity for item in cart_items)
        
        return render_template('cart.html', 
                             cart_items=cart_items, 
                             total=total,
                             cart_count=len(cart_items))
                             
    except Exception as e:
        flash('Произошла ошибка при загрузке корзины', 'danger')
        return render_template('cart.html', cart_items=[], total=0, cart_count=0)

@app.route('/remove_from_cart/<int:cart_item_id>')
@login_required
def remove_from_cart(cart_item_id):
    try:
        cart_item = CartItem.query.get_or_404(cart_item_id)
        
        if cart_item.user_id != current_user.id:
            flash('Доступ запрещен', 'danger')
            return redirect(url_for('cart'))
        
        product_name = cart_item.product.name
        db.session.delete(cart_item)
        db.session.commit()
        
        flash(f'"{product_name}" удален из корзины', 'info')
        
    except Exception as e:
        db.session.rollback()
        flash('Произошла ошибка при удалении товара из корзины', 'danger')
    
    return redirect(url_for('cart'))

@app.route('/update_cart_quantity/<int:cart_item_id>', methods=['POST'])
@login_required
def update_cart_quantity(cart_item_id):
    try:
        cart_item = CartItem.query.get_or_404(cart_item_id)
        
        if cart_item.user_id != current_user.id:
            return jsonify({'success': False, 'error': 'Доступ запрещен'})
        
        new_quantity = request.json.get('quantity', 1)
        
        if new_quantity < 1:
            db.session.delete(cart_item)
            db.session.commit()
            return jsonify({
                'success': True, 
                'removed': True,
                'message': 'Товар удален из корзины'
            })
        
        if new_quantity > cart_item.product.stock:
            return jsonify({
                'success': False, 
                'error': f'Недостаточно товара на складе. Доступно: {cart_item.product.stock} шт.'
            })
        
        cart_item.quantity = new_quantity
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'quantity': cart_item.quantity
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Произошла ошибка'})

@app.route('/clear_cart')
@login_required
def clear_cart():
    try:
        deleted_count = CartItem.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()
        
        flash(f'Корзина очищена. Удалено товаров: {deleted_count}', 'info')
        
    except Exception as e:
        db.session.rollback()
        flash('Произошла ошибка при очистке корзины', 'danger')
    
    return redirect(url_for('cart'))

@app.route('/checkout')
@login_required
def checkout():
    """Страница оформления заказа"""
    try:
        cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
        if not cart_items:
            flash('Ваша корзина пуста. Добавьте товары перед оформлением заказа.', 'warning')
            return redirect(url_for('cart'))
        
        total = sum(float(item.product.price) * item.quantity for item in cart_items)
        
        # Проверяем наличие товаров на складе
        for item in cart_items:
            if item.quantity > item.product.stock:
                flash(f'Недостаточно товара "{item.product.name}" на складе. Доступно: {item.product.stock} шт.', 'danger')
                return redirect(url_for('cart'))
        
        return render_template('checkout.html', 
                             cart_items=cart_items, 
                             total=total,
                             cart_count=len(cart_items))
    except Exception as e:
        flash('Произошла ошибка при загрузке страницы оформления заказа', 'danger')
        return redirect(url_for('cart'))

@app.route('/place_order', methods=['POST'])
@login_required
def place_order():
    """Создание заказа"""
    try:
        cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
        if not cart_items:
            flash('Ваша корзина пуста', 'warning')
            return redirect(url_for('cart'))
        
        # Проверяем наличие товаров на складе
        for item in cart_items:
            if item.quantity > item.product.stock:
                flash(f'Недостаточно товара "{item.product.name}" на складе. Доступно: {item.product.stock} шт.', 'danger')
                return redirect(url_for('cart'))
        
        # Получаем данные из формы
        first_name = request.form.get('first_name', current_user.first_name)
        last_name = request.form.get('last_name', current_user.last_name)
        phone = request.form.get('phone', '')
        delivery_type = request.form.get('delivery_type', 'pickup')
        notes = request.form.get('notes', '')
        
        # Валидация номера телефона на сервере
        import re
        
        def validate_phone(phone_number):
            """Валидация белорусского/российского номера телефона"""
            # Удаляем все пробелы, дефисы, скобки
            cleaned = re.sub(r'[\s\-\(\)]', '', phone_number)
            # Паттерн для белорусских и российских номеров
            pattern = r'^(?:\+375|375|80|\+7|7|8)(29|33|44|25|9\d{2})\d{7}$'
            return bool(re.match(pattern, cleaned))
        
        if not phone:
            flash('Пожалуйста, введите номер телефона', 'danger')
            return redirect(url_for('checkout'))
        
        if not validate_phone(phone):
            flash('Пожалуйста, введите корректный номер телефона.', 'danger')
            return redirect(url_for('checkout'))
        
        # Обновляем данные пользователя
        current_user.first_name = first_name
        current_user.last_name = last_name
        current_user.phone = phone
        
        # Создаем адрес доставки если нужна доставка
        shipping_address = None
        if delivery_type == 'delivery':
            city = request.form.get('city', '')
            street = request.form.get('street', '')
            building = request.form.get('building', '')
            apartment = request.form.get('apartment', '')
            postal_code = request.form.get('postal_code', '')
            
            if city and street and building:
                address = Address(
                    user_id=current_user.id,
                    title='Доставка заказа',
                    country='Беларусь',
                    city=city,
                    street=street,
                    building=building,
                    apartment=apartment,
                    postal_code=postal_code
                )
                db.session.add(address)
                db.session.flush()
                shipping_address = address.id
        
        # Рассчитываем общую сумму
        total_amount = sum(float(item.product.price) * item.quantity for item in cart_items)
        
        # Создаем заказ
        order = Order(
            order_number=generate_order_number(),
            user_id=current_user.id,
            status=OrderStatus.PENDING,
            total_amount=total_amount,
            shipping_address_id=shipping_address,
            notes=notes or f'Способ получения: {delivery_type}'
        )
        db.session.add(order)
        db.session.flush()
        
        # Создаем элементы заказа и уменьшаем остатки
        for cart_item in cart_items:
            order_item = OrderItem(
                order_id=order.id,
                product_id=cart_item.product_id,
                quantity=cart_item.quantity,
                unit_price=float(cart_item.product.price),
                total_price=float(cart_item.product.price) * cart_item.quantity
            )
            db.session.add(order_item)
            
            # Уменьшаем остаток на складе
            cart_item.product.stock -= cart_item.quantity
        
        # Очищаем корзину
        CartItem.query.filter_by(user_id=current_user.id).delete()
        
        # Сохраняем все изменения
        db.session.commit()
        
        flash(f'Заказ №{order.order_number} успешно оформлен! С вами свяжется менеджер для подтверждения.', 'success')
        return redirect(url_for('my_orders'))
        
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при оформлении заказа: {str(e)}', 'danger')
        return redirect(url_for('checkout'))

@app.route('/my_orders')
@login_required
def my_orders():
    """Страница с заказами пользователя"""
    try:
        # Если пользователь админ - показываем ВСЕ заказы
        if current_user.role == UserRole.ADMIN:
            orders = Order.query.order_by(Order.created_at.desc()).all()
        else:
            orders = Order.query.filter_by(user_id=current_user.id)\
                               .order_by(Order.created_at.desc()).all()
        
        return render_template('my_order.html', 
                             orders=orders,
                             OrderStatus=OrderStatus)
    except Exception as e:
        flash('Ошибка при загрузке заказов', 'danger')
        return render_template('my_order.html', orders=[])

@app.route('/request_order_cancel/<int:order_id>', methods=['POST'])
@login_required
def request_order_cancel(order_id):
    try:
        order = Order.query.get_or_404(order_id)
        
        # Проверяем, что заказ принадлежит пользователю
        if order.user_id != current_user.id:
            flash('Этот заказ вам не принадлежит', 'danger')
            return redirect(url_for('my_orders'))
        
        # Проверяем, что заказ еще не обработан/не отправлен
        if order.status.value not in ['pending', 'processing']:
            flash('Невозможно отменить заказ в текущем статусе', 'danger')
            return redirect(url_for('my_orders'))
        
        # Создаем уведомление для администраторов
        admin_users = User.query.filter_by(role=UserRole.ADMIN).all()
        
        for admin in admin_users:
            notification = Notification(
                user_id=admin.id,
                order_id=order.id,
                notification_type='cancel_request',
                message=f'Пользователь {current_user.username} (ID: {current_user.id}) запросил отмену заказа #{order.order_number}. Сумма заказа: {format_price(order.total_amount)} руб.'
            )
            db.session.add(notification)
        
        db.session.commit()
        
        flash('Запрос на отмену заказа отправлен администраторам', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при отправке запроса: {str(e)}', 'danger')
    
    return redirect(url_for('my_orders'))

@app.route('/admin/cancel_order_direct/<int:order_id>', methods=['POST'])
@login_required
def admin_cancel_order_direct(order_id):
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('my_orders'))
    
    try:
        order = Order.query.get_or_404(order_id)
        
        # Проверяем, что заказ можно отменить
        if order.status.value not in ['pending', 'processing']:
            flash('Невозможно отменить заказ в текущем статусе', 'danger')
            return redirect(url_for('my_orders'))
        
        order_number = order.order_number
        username = order.user.username
        
        # Возвращаем товары на склад
        for item in order.items:
            item.product.stock += item.quantity
        
        order.status = OrderStatus.CANCELLED
        
        # Создаем уведомление для пользователя
        notification = Notification(
            user_id=order.user_id,
            order_id=order.id,
            notification_type='order_cancelled',
            message=f'Ваш заказ #{order.order_number} был отменен администратором'
        )
        db.session.add(notification)
        
        db.session.commit()
        
        flash(f'Заказ #{order_number} пользователя {username} успешно отменен! Товары возвращены на склад.', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при отмене заказа: {str(e)}', 'danger')
    
    return redirect(url_for('my_orders'))

@app.route('/profile')
@login_required
def profile():
    try:
        user_orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).limit(5).all()
        return render_template('profile.html', user_orders=user_orders)
    except:
        return render_template('profile.html', user_orders=[])

@app.route('/search')
def search():
    try:
        query = request.args.get('q', '')
        if not query:
            return redirect(url_for('index'))
        
        products = Product.query.filter(
            Product.name.ilike(f'%{query}%') | 
            Product.description.ilike(f'%{query}%') |
            Product.part_number.ilike(f'%{query}%')
        ).filter_by(is_active=True).all()
        
        categories = Category.query.filter_by(is_active=True).all()
        
        return render_template('index.html', 
                             products=products, 
                             categories=categories,
                             search=query,
                             search_query=query)
    except:
        return redirect(url_for('index'))

# АДМИН-МАРШРУТЫ

@app.route('/admin')
@login_required
def admin():
    # Проверяем, что пользователь действительно администратор
    if not current_user.is_authenticated or current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('index'))
    
    try:
        db.session.rollback()
        
        products = Product.query.filter_by(is_active=True).all()
        categories = Category.query.all()
        users = User.query.all()
        manufacturers = Manufacturer.query.all()
        
        # Создаем статистику популярных товаров вручную
        popular_products_list = []
        try:
            # Пытаемся получить данные из VIEW
            result = db.session.execute(text("""
                SELECT p.id, p.name, SUM(oi.quantity) as total_sold, 
                       COUNT(DISTINCT oi.order_id) as order_count, p.price
                FROM products p
                LEFT JOIN order_items oi ON p.id = oi.product_id
                GROUP BY p.id, p.name, p.price
                ORDER BY total_sold DESC NULLS LAST, order_count DESC NULLS LAST
                LIMIT 5
            """))
            
            for row in result:
                popular_products_list.append({
                    'id': row[0],
                    'name': row[1],
                    'total_sold': row[2] or 0,
                    'order_count': row[3] or 0,
                    'price': row[4]
                })
        except:
            # Если VIEW нет, создаем упрощенную версию
            for product in products[:5]:
                # Подсчитываем количество проданных единиц
                total_sold = sum(item.quantity for order in Order.query.all() 
                               for item in order.items if item.product_id == product.id)
                # Подсчитываем количество заказов
                order_count = sum(1 for order in Order.query.all() 
                                for item in order.items if item.product_id == product.id)
                
                popular_products_list.append({
                    'id': product.id,
                    'name': product.name,
                    'total_sold': total_sold,
                    'order_count': order_count,
                    'price': product.price
                })
        
        stats = {
            'total_products': Product.query.filter_by(is_active=True).count(),
            'total_categories': Category.query.count(),
            'total_users': User.query.count(),
            'total_manufacturers': Manufacturer.query.count(),
            'low_stock_products': Product.query.filter(Product.stock < 5, Product.is_active == True).count(),
            'total_orders': Order.query.count(),
        }
        
        return render_template('admin.html', 
                             products=products, 
                             categories=categories,
                             users=users,
                             manufacturers=manufacturers,
                             stats=stats,
                             popular_products=popular_products_list)
    except Exception as e:
        flash(f'Ошибка при загрузке админ-панели: {str(e)}', 'danger')
        return redirect(url_for('index'))

@app.route('/admin/add_product', methods=['POST'])
@login_required
def add_product():
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('index'))
    
    try:
        name = request.form['name']
        description = request.form.get('description', '')
        price = float(request.form['price'])
        stock = int(request.form['stock'])
        category_id = int(request.form['category_id'])
        part_number = request.form['part_number']
        manufacturer_id = request.form.get('manufacturer_id')
        
        if Product.query.filter_by(part_number=part_number).first():
            flash('Товар с таким артикулом уже существует', 'warning')
            return redirect(url_for('admin'))
        
        # Обработка загруженного файла
        image_url = None
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename != '':
                saved_path = save_uploaded_file(file)
                if saved_path:
                    image_url = saved_path
                else:
                    flash('Неподдерживаемый формат изображения. Разрешены: PNG, JPG, JPEG, GIF, WEBP', 'warning')
        
        # Если не загрузили файл, проверяем URL
        if not image_url and request.form.get('image_url'):
            image_url = request.form.get('image_url')
        
        product = Product(
            name=name,
            description=description,
            price=price,
            stock=stock,
            category_id=category_id,
            part_number=part_number,
            manufacturer_id=manufacturer_id if manufacturer_id else None,
            image_url=image_url
        )
        
        db.session.add(product)
        db.session.commit()
        
        flash(f'Товар "{name}" успешно добавлен!', 'success')
        
    except Exception as e:
        flash(f'Ошибка при добавлении товара: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('admin'))

@app.route('/admin/edit_product/<int:product_id>', methods=['POST'])
@login_required
def edit_product(product_id):
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('index'))
    
    try:
        product = Product.query.get_or_404(product_id)
        
        product.name = request.form['name']
        product.description = request.form.get('description', '')
        product.price = float(request.form['price'])
        product.stock = int(request.form['stock'])
        product.category_id = int(request.form['category_id'])
        product.part_number = request.form['part_number']
        product.manufacturer_id = request.form.get('manufacturer_id')
        
        # Обработка загруженного файла
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename != '':
                saved_path = save_uploaded_file(file)
                if saved_path:
                    # Удаляем старое изображение если оно было загружено локально
                    if product.image_url and product.image_url.startswith('uploads/'):
                        old_path = os.path.join('static', product.image_url)
                        if os.path.exists(old_path):
                            os.remove(old_path)
                    
                    product.image_url = saved_path
                else:
                    flash('Неподдерживаемый формат изображения', 'warning')
        
        # Если не загрузили файл, обновляем URL
        elif request.form.get('image_url'):
            product.image_url = request.form.get('image_url')
        
        db.session.commit()
        flash(f'Товар "{product.name}" успешно обновлен!', 'success')
        
    except Exception as e:
        flash(f'Ошибка при обновлении товара: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('admin'))

@app.route('/admin/delete_product_image/<int:product_id>', methods=['POST'])
@login_required
def delete_product_image(product_id):
    if current_user.role != UserRole.ADMIN:
        return jsonify({'success': False, 'error': 'Доступ запрещен'})
    
    try:
        product = Product.query.get_or_404(product_id)
        
        # Удаляем файл с диска если он локальный
        if product.image_url and product.image_url.startswith('uploads/'):
            file_path = os.path.join('static', product.image_url)
            if os.path.exists(file_path):
                os.remove(file_path)
        
        product.image_url = None
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Изображение удалено'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/delete_product/<int:product_id>')
@login_required
def delete_product(product_id):
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('index'))
    
    try:
        product = Product.query.get_or_404(product_id)
        product_name = product.name
        
        # Удаляем изображение с диска если оно было загружено локально
        if product.image_url and product.image_url.startswith('uploads/'):
            file_path = os.path.join('static', product.image_url)
            if os.path.exists(file_path):
                os.remove(file_path)
        
        product.is_active = False
        db.session.commit()
        
        flash(f'Товар "{product_name}" деактивирован!', 'success')
    except Exception as e:
        flash(f'Ошибка при деактивации товара: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('admin'))

@app.route('/admin/activate_product/<int:product_id>')
@login_required
def activate_product(product_id):
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('index'))
    
    try:
        product = Product.query.get_or_404(product_id)
        product_name = product.name
        
        product.is_active = True
        db.session.commit()
        
        flash(f'Товар "{product_name}" активирован!', 'success')
    except:
        flash('Ошибка при активации товара', 'danger')
        db.session.rollback()
    
    return redirect(url_for('admin'))

@app.route('/admin/add_category', methods=['POST'])
@login_required
def add_category():
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('index'))
    
    try:
        name = request.form['name']
        description = request.form.get('description', '')
        
        if Category.query.filter_by(name=name).first():
            flash('Категория с таким названием уже существует', 'warning')
            return redirect(url_for('admin'))
        
        category = Category(name=name, description=description)
        db.session.add(category)
        db.session.commit()
        
        flash(f'Категория "{name}" успешно добавлена!', 'success')
    except Exception as e:
        flash(f'Ошибка при добавлении категории: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('admin'))

@app.route('/admin/delete_category/<int:category_id>')
@login_required
def delete_category(category_id):
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('index'))
    
    try:
        category = Category.query.get_or_404(category_id)
        category_name = category.name
        
        if category.products:
            flash(f'Нельзя удалить категорию "{category_name}", так как в ней есть товары', 'danger')
            return redirect(url_for('admin'))
        
        db.session.delete(category)
        db.session.commit()
        
        flash(f'Категория "{category_name}" успешно удалена!', 'success')
    except Exception as e:
        flash(f'Ошибка при удалении категории: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('admin'))

@app.route('/admin/add_manufacturer', methods=['POST'])
@login_required
def add_manufacturer():
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('index'))
    
    try:
        name = request.form['name']
        description = request.form.get('description', '')
        country = request.form.get('country', '')
        
        if Manufacturer.query.filter_by(name=name).first():
            flash('Производитель с таким названием уже существует', 'warning')
            return redirect(url_for('admin'))
        
        manufacturer = Manufacturer(
            name=name, 
            description=description,
            country=country
        )
        db.session.add(manufacturer)
        db.session.commit()
        
        flash(f'Производитель "{name}" успешно добавлен!', 'success')
    except Exception as e:
        flash(f'Ошибка при добавлении производителя: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('admin'))

# УПРАВЛЕНИЕ ЗАКАЗАМИ ДЛЯ АДМИНОВ

@app.route('/admin/all_orders')
@login_required
def admin_all_orders():
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('index'))
    
    try:
        status_filter = request.args.get('status', '')
        search_query = request.args.get('search', '')
        
        query = Order.query
        
        if status_filter:
            query = query.filter_by(status=OrderStatus(status_filter))
        
        if search_query:
            query = query.join(User).filter(
                (User.username.ilike(f'%{search_query}%')) |
                (User.email.ilike(f'%{search_query}%')) |
                (Order.order_number.ilike(f'%{search_query}%'))
            )
        
        orders = query.order_by(Order.created_at.desc()).all()
        
        # Получаем количество непрочитанных уведомлений
        unread_count = Notification.query.filter_by(is_read=False).count()
        
        return render_template('admin_all_orders.html', 
                             orders=orders,
                             OrderStatus=OrderStatus,
                             unread_count=unread_count,
                             current_status=status_filter,
                             search_query=search_query)
    except Exception as e:
        flash(f'Ошибка при загрузке заказов: {str(e)}', 'danger')
        return redirect(url_for('admin'))

@app.route('/admin/user_orders/<int:user_id>')
@login_required
def admin_user_orders(user_id):
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('index'))
    
    try:
        user = User.query.get_or_404(user_id)
        orders = Order.query.filter_by(user_id=user_id)\
                          .order_by(Order.created_at.desc()).all()
        
        return render_template('admin_user_orders.html', 
                             user=user,
                             orders=orders,
                             OrderStatus=OrderStatus)
    except Exception as e:
        flash(f'Ошибка при загрузке заказов пользователя: {str(e)}', 'danger')
        return redirect(url_for('admin_all_orders'))

@app.route('/admin/update_order_status/<int:order_id>', methods=['POST'])
@login_required
def update_order_status(order_id):
    if current_user.role != UserRole.ADMIN:
        return jsonify({'success': False, 'error': 'Доступ запрещен'})
    
    try:
        order = Order.query.get_or_404(order_id)
        new_status = request.json.get('status')
        
        if new_status not in [status.value for status in OrderStatus]:
            return jsonify({'success': False, 'error': 'Неверный статус'})
        
        old_status = order.status.value
        order.status = OrderStatus(new_status)
        db.session.commit()
        
        # Создаем уведомление для пользователя
        notification = Notification(
            user_id=order.user_id,
            order_id=order.id,
            notification_type='status_change',
            message=f'Статус вашего заказа #{order.order_number} изменен с "{old_status}" на "{new_status}"'
        )
        db.session.add(notification)
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': f'Статус заказа #{order.order_number} обновлен'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})

# Маршрут для отмены заказа админом (из раздела уведомлений)
@app.route('/admin/cancel_order/<int:order_id>', methods=['POST'])
@login_required
def admin_cancel_order(order_id):
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('index'))
    
    try:
        order = Order.query.get_or_404(order_id)
        
        # Проверяем, что заказ можно отменить
        if order.status.value not in ['pending', 'processing']:
            flash('Невозможно отменить заказ в текущем статусе', 'danger')
            return redirect(url_for('admin_notifications'))
        
        order_number = order.order_number
        username = order.user.username
        
        # Возвращаем товары на склад
        for item in order.items:
            item.product.stock += item.quantity
        
        # УДАЛЯЕМ заказ из базы данных полностью
        # Сначала удаляем связанные записи
        Notification.query.filter_by(order_id=order.id).delete()
        OrderItem.query.filter_by(order_id=order.id).delete()
        
        # Затем удаляем сам заказ
        db.session.delete(order)
        db.session.commit()
        
        flash(f'Заказ #{order_number} пользователя {username} успешно отменен и удален! Товары возвращены на склад.', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при отмене заказа: {str(e)}', 'danger')
    
    return redirect(url_for('admin_notifications'))

# УПРАВЛЕНИЕ УВЕДОМЛЕНИЯМИ

@app.route('/admin/notifications')
@login_required
def admin_notifications():
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('index'))
    
    try:
        # Получаем ВСЕ непрочитанные уведомления
        notifications = Notification.query.filter_by(is_read=False)\
                                        .order_by(Notification.created_at.desc()).all()
        
        # Для отладки выведем информацию
        print(f"📢 Найдено {len(notifications)} непрочитанных уведомлений")
        for n in notifications:
            print(f"  - ID: {n.id}, Тип: {n.notification_type}, Сообщение: {n.message[:50]}...")
        
        return render_template('admin_notifications.html', 
                             notifications=notifications)
    except Exception as e:
        flash(f'Ошибка при загрузке уведомлений: {str(e)}', 'danger')
        print(f"❌ Ошибка при загрузке уведомлений: {e}")
        return redirect(url_for('admin'))

@app.route('/admin/mark_notification_read/<int:notification_id>', methods=['POST'])
@login_required
def mark_notification_read(notification_id):
    if current_user.role != UserRole.ADMIN:
        return jsonify({'success': False, 'error': 'Доступ запрещен'})
    
    try:
        notification = Notification.query.get_or_404(notification_id)
        notification.is_read = True
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Уведомление помечено как прочитанное'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/mark_all_notifications_read', methods=['POST'])
@login_required
def mark_all_notifications_read():
    if current_user.role != UserRole.ADMIN:
        return jsonify({'success': False, 'error': 'Доступ запрещен'})
    
    try:
        Notification.query.filter_by(is_read=False).update({'is_read': True})
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Все уведомления помечены как прочитанные'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})

# УПРАВЛЕНИЕ ПОЛЬЗОВАТЕЛЯМИ

@app.route('/admin/manage_users')
@login_required
def manage_users():
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('index'))
    
    try:
        users = User.query.all()
        return render_template('manage_users.html', users=users)
    except:
        flash('Ошибка при загрузке пользователей', 'danger')
        return redirect(url_for('admin'))

@app.route('/admin/update_user_role/<int:user_id>', methods=['POST'])
@login_required
def update_user_role(user_id):
    if current_user.role != UserRole.ADMIN:
        return jsonify({'success': False, 'error': 'Доступ запрещен'})
    
    try:
        user = User.query.get_or_404(user_id)
        new_role = request.json.get('role')
        
        if new_role not in [role.value for role in UserRole]:
            return jsonify({'success': False, 'error': 'Неверная роль'})
        
        user.role = UserRole(new_role)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Роль пользователя обновлена'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})

@app.route('/static/uploads/<path:filename>')
def serve_uploaded_file(filename):
    return send_from_directory('static/uploads', filename)

@app.context_processor
def utility_processor():
    def format_price(price):
        if price is None:
            return "0.00"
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
    
    def get_cart_items():
        if current_user.is_authenticated:
            try:
                return CartItem.query.filter_by(user_id=current_user.id).all()
            except:
                return []
        return []
    
    def is_admin():
        if not current_user.is_authenticated:
            return False
        return current_user.role == UserRole.ADMIN
    
    def is_manager():
        if not current_user.is_authenticated:
            return False
        return current_user.role == UserRole.MANAGER
    
    def get_image_url(image_url):
        if not image_url:
            return '/static/images/placeholder.png'
        
        # Если это полный URL (внешняя ссылка), возвращаем как есть
        if image_url.startswith(('http://', 'https://')):
            return image_url
        
        # Если это уже путь со /static/, возвращаем как есть
        if image_url.startswith('/static/'):
            return image_url
        
        # Если это локальный путь из uploads, добавляем /static/
        if image_url.startswith('uploads/'):
            return f'/static/{image_url}'
        
        # В любом другом случае возвращаем placeholder
        return '/static/images/placeholder.png'
    
    def get_unread_notifications_count():
        if not current_user.is_authenticated:
            return 0
        try:
            if current_user.role == UserRole.ADMIN:
                return Notification.query.filter_by(is_read=False).count()
            else:
                return Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
        except:
            return 0
    
    return {
        'format_price': format_price,
        'get_cart_count': get_cart_count,
        'get_cart_items': get_cart_items,
        'is_admin': is_admin,
        'is_manager': is_manager,
        'get_image_url': get_image_url,
        'get_unread_notifications_count': get_unread_notifications_count,
        'UserRole': UserRole
    }

@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('500.html'), 500

@app.errorhandler(403)
def forbidden_error(error):
    return render_template('403.html'), 403

@app.before_request
def before_request():
    try:
        db.session.execute(text('SELECT 1'))
    except:
        db.session.rollback()

if __name__ == '__main__':
    with app.app_context():
        print("🚀 Запуск приложения AVZAP - Магазин автозапчастей")
        print("=" * 50)
        
        create_tables_safe()
        create_initial_data_safe()
        
        print("=" * 50)
        print("✅ Приложение готово к работе!")
        print("\n🌐 Доступно по адресу: http://localhost:5000")
        print("📁 Папка для загрузок: static/uploads/products/")
        print("🖼️  Изображения будут доступны по пути: /static/uploads/products/")
        print("🔑 Админ: admin / admin123")
        print("👤 Пользователь: user / user123")
        
    app.run(debug=True, host='0.0.0.0', port=5000)