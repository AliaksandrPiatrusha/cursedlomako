from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models import db, Product, Category, User, Manufacturer, Order, OrderItem, Notification, OrderStatus, UserRole
from utils import save_uploaded_file
from sqlalchemy import text
import os

admin_bp = Blueprint('admin', __name__)

# Проверка прав администратора для всех маршрутов этого модуля
@admin_bp.before_request
@login_required
def check_admin():
    if current_user.role != UserRole.ADMIN:
        flash('Доступ запрещен. Требуются права администратора.', 'danger')
        return redirect(url_for('main.index'))

@admin_bp.route('/')
def dashboard():
    products = Product.query.filter_by(is_active=True).all()
    categories = Category.query.all()
    users = User.query.all()
    manufacturers = Manufacturer.query.all()
    
    # Статистика популярных товаров
    popular_products_list = []
    try:
        result = db.session.execute(text("""
            SELECT p.id, p.name, SUM(oi.quantity) as total_sold, 
                   COUNT(DISTINCT oi.order_id) as order_count, p.price
            FROM products p
            LEFT JOIN order_items oi ON p.id = oi.product_id
            GROUP BY p.id, p.name, p.price
            ORDER BY total_sold DESC NULLS LAST LIMIT 5
        """))
        for row in result:
            popular_products_list.append({
                'id': row[0], 'name': row[1], 'total_sold': row[2] or 0,
                'order_count': row[3] or 0, 'price': row[4]
            })
    except:
        popular_products_list = []

    stats = {
        'total_products': Product.query.filter_by(is_active=True).count(),
        'total_categories': Category.query.count(),
        'total_users': User.query.count(),
        'total_manufacturers': Manufacturer.query.count(),
        'low_stock_products': Product.query.filter(Product.stock < 5, Product.is_active == True).count(),
        'total_orders': Order.query.count(),
    }
    return render_template('admin.html', products=products, categories=categories, 
                           users=users, manufacturers=manufacturers, stats=stats, 
                           popular_products=popular_products_list)

@admin_bp.route('/add_product', methods=['POST'])
def add_product():
    try:
        image_url = save_uploaded_file(request.files.get('image')) or request.form.get('image_url')
        product = Product(
            name=request.form['name'],
            description=request.form.get('description', ''),
            price=float(request.form['price']),
            stock=int(request.form['stock']),
            category_id=int(request.form['category_id']),
            part_number=request.form['part_number'],
            manufacturer_id=request.form.get('manufacturer_id') or None,
            image_url=image_url
        )
        db.session.add(product)
        db.session.commit()
        flash(f'Товар "{product.name}" добавлен', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка: {str(e)}', 'danger')
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/all_orders')
def all_orders():
    status_filter = request.args.get('status', '')
    query = Order.query
    if status_filter:
        query = query.filter_by(status=OrderStatus(status_filter))
    orders = query.order_by(Order.created_at.desc()).all()
    return render_template('admin_all_orders.html', orders=orders, OrderStatus=OrderStatus)

@admin_bp.route('/update_order_status/<int:order_id>', methods=['POST'])
def update_order_status(order_id):
    order = Order.query.get_or_404(order_id)
    new_status = request.json.get('status')
    order.status = OrderStatus(new_status)
    
    notification = Notification(
        user_id=order.user_id, order_id=order.id, notification_type='status_change',
        message=f'Статус заказа #{order.order_number} изменен на {new_status}'
    )
    db.session.add(notification)
    db.session.commit()
    return jsonify({'success': True, 'message': 'Статус обновлен'})

@admin_bp.route('/manage_users')
def manage_users():
    users = User.query.all()
    return render_template('manage_users.html', users=users)

@admin_bp.route('/notifications')
def notifications():
    unread = Notification.query.filter_by(is_read=False).order_by(Notification.created_at.desc()).all()
    return render_template('admin_notification.html', notifications=unread)