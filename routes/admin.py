from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, make_response
from flask_login import login_required, current_user
from models import db, Product, Category, User, Manufacturer, Order, OrderItem, Notification, OrderStatus, UserRole
from utils import save_uploaded_file
from sqlalchemy import text
import os
import csv
import io

admin_bp = Blueprint('admin', __name__)

# Защита всех маршрутов в Blueprint: только для администраторов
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
        # Если VIEW или сложный запрос не срабатывает, делаем расчет через ORM
        for product in products[:5]:
            total_sold = sum(item.quantity for order in Order.query.all() for item in order.items if item.product_id == product.id)
            order_count = sum(1 for order in Order.query.all() for item in order.items if item.product_id == product.id)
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

@admin_bp.route('/export_report')
def export_report():
    """Генерация комплексного отчета в CSV для Excel"""
    si = io.StringIO()
    # utf-8-sig добавляет BOM, чтобы Excel корректно читал кириллицу
    cw = csv.writer(si)

    # 1. Секция Пользователи
    cw.writerow(['--- ОТЧЕТ ПО ПОЛЬЗОВАТЕЛЯМ ---'])
    cw.writerow(['ID', 'Имя пользователя', 'Email', 'Имя', 'Фамилия', 'Роль', 'Дата регистрации'])
    for u in User.query.all():
        cw.writerow([u.id, u.username, u.email, u.first_name, u.last_name, u.role.value, u.created_at.strftime('%Y-%m-%d %H:%M:%S')])
    
    cw.writerow([])

    # 2. Секция Товары
    cw.writerow(['--- ОТЧЕТ ПО ТОВАРАМ ---'])
    cw.writerow(['ID', 'Название', 'Артикул', 'Цена', 'Склад', 'Категория', 'Производитель'])
    for p in Product.query.all():
        cat_name = p.category.name if p.category else 'Нет'
        man_name = p.manufacturer.name if p.manufacturer else 'Нет'
        cw.writerow([p.id, p.name, p.part_number, p.price, p.stock, cat_name, man_name])

    cw.writerow([])

    # 3. Секция Заказы
    cw.writerow(['--- ОТЧЕТ ПО ЗАКАЗАМ ---'])
    cw.writerow(['Номер заказа', 'Дата', 'Пользователь', 'Статус', 'Сумма (руб)'])
    for o in Order.query.all():
        cw.writerow([o.order_number, o.created_at.strftime('%Y-%m-%d %H:%M:%S'), o.user.username, o.status.value, o.total_amount])

    output = make_response(si.getvalue().encode('utf-8-sig'))
    output.headers["Content-Disposition"] = "attachment; filename=avzap_report.csv"
    output.headers["Content-type"] = "text/csv"
    return output

@admin_bp.route('/add_product', methods=['POST'])
def add_product():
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
            return redirect(url_for('admin.dashboard'))
        
        image_url = None
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename != '':
                saved_path = save_uploaded_file(file)
                if saved_path:
                    image_url = saved_path
        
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
    
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/edit_product/<int:product_id>', methods=['POST'])
def edit_product(product_id):
    try:
        product = Product.query.get_or_404(product_id)
        
        product.name = request.form['name']
        product.description = request.form.get('description', '')
        product.price = float(request.form['price'])
        product.stock = int(request.form['stock'])
        product.category_id = int(request.form['category_id'])
        product.part_number = request.form['part_number']
        product.manufacturer_id = request.form.get('manufacturer_id') or None
        
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename != '':
                saved_path = save_uploaded_file(file)
                if saved_path:
                    if product.image_url and product.image_url.startswith('uploads/'):
                        old_path = os.path.join('static', product.image_url)
                        if os.path.exists(old_path):
                            os.remove(old_path)
                    product.image_url = saved_path
        
        elif request.form.get('image_url'):
            product.image_url = request.form.get('image_url')
        
        db.session.commit()
        flash(f'Товар "{product.name}" успешно обновлен!', 'success')
        
    except Exception as e:
        flash(f'Ошибка при обновлении товара: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/delete_product_image/<int:product_id>', methods=['POST'])
def delete_product_image(product_id):
    try:
        product = Product.query.get_or_404(product_id)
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

@admin_bp.route('/delete_product/<int:product_id>')
def delete_product(product_id):
    try:
        product = Product.query.get_or_404(product_id)
        product.is_active = False
        db.session.commit()
        flash(f'Товар "{product.name}" деактивирован!', 'success')
    except Exception as e:
        flash(f'Ошибка при деактивации товара: {str(e)}', 'danger')
        db.session.rollback()
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/activate_product/<int:product_id>')
def activate_product(product_id):
    try:
        product = Product.query.get_or_404(product_id)
        product.is_active = True
        db.session.commit()
        flash(f'Товар "{product.name}" активирован!', 'success')
    except:
        flash('Ошибка при активации товара', 'danger')
        db.session.rollback()
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/add_category', methods=['POST'])
def add_category():
    try:
        name = request.form['name']
        description = request.form.get('description', '')
        if Category.query.filter_by(name=name).first():
            flash('Категория уже существует', 'warning')
            return redirect(url_for('admin.dashboard'))
        category = Category(name=name, description=description)
        db.session.add(category)
        db.session.commit()
        flash(f'Категория "{name}" добавлена!', 'success')
    except Exception as e:
        flash(f'Ошибка: {str(e)}', 'danger')
        db.session.rollback()
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/delete_category/<int:category_id>')
def delete_category(category_id):
    try:
        category = Category.query.get_or_404(category_id)
        if category.products:
            flash(f'В категории "{category.name}" есть товары', 'danger')
            return redirect(url_for('admin.dashboard'))
        db.session.delete(category)
        db.session.commit()
        flash(f'Категория удалена!', 'success')
    except Exception as e:
        flash(f'Ошибка: {str(e)}', 'danger')
        db.session.rollback()
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/add_manufacturer', methods=['POST'])
def add_manufacturer():
    try:
        name = request.form['name']
        description = request.form.get('description', '')
        country = request.form.get('country', '')
        if Manufacturer.query.filter_by(name=name).first():
            flash('Производитель уже существует', 'warning')
            return redirect(url_for('admin.dashboard'))
        manufacturer = Manufacturer(name=name, description=description, country=country)
        db.session.add(manufacturer)
        db.session.commit()
        flash(f'Производитель "{name}" добавлен!', 'success')
    except Exception as e:
        flash(f'Ошибка: {str(e)}', 'danger')
        db.session.rollback()
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/all_orders')
def all_orders():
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
        return render_template('admin_all_orders.html', orders=orders, OrderStatus=OrderStatus)
    except Exception as e:
        flash(f'Ошибка: {str(e)}', 'danger')
        return redirect(url_for('admin.dashboard'))

@admin_bp.route('/user_orders/<int:user_id>')
def user_orders(user_id):
    user = User.query.get_or_404(user_id)
    orders = Order.query.filter_by(user_id=user_id).order_by(Order.created_at.desc()).all()
    return render_template('admin_user_orders.html', user=user, orders=orders, OrderStatus=OrderStatus)

@admin_bp.route('/update_order_status/<int:order_id>', methods=['POST'])
def update_order_status(order_id):
    try:
        order = Order.query.get_or_404(order_id)
        new_status = request.json.get('status')
        if new_status not in [status.value for status in OrderStatus]:
            return jsonify({'success': False, 'error': 'Неверный статус'})
        old_status = order.status.value
        order.status = OrderStatus(new_status)
        notification = Notification(
            user_id=order.user_id, order_id=order.id, notification_type='status_change',
            message=f'Статус заказа #{order.order_number} изменен на "{new_status}"'
        )
        db.session.add(notification)
        db.session.commit()
        return jsonify({'success': True, 'message': f'Статус заказа #{order.order_number} обновлен'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})

@admin_bp.route('/cancel_order_direct/<int:order_id>', methods=['POST'])
def cancel_order_direct(order_id):
    """Отмена заказа с возвратом товара и удалением записи (перенесено из HTML)"""
    try:
        order = Order.query.get_or_404(order_id)
        if order.status.value not in ['pending', 'processing']:
            flash('Невозможно отменить заказ в текущем статусе', 'danger')
            return redirect(url_for('admin.all_orders'))
            
        order_number = order.order_number
        username = order.user.username
        
        # Возвращаем товары на склад
        for item in order.items:
            item.product.stock += item.quantity
            
        # Удаляем связанные записи
        Notification.query.filter_by(order_id=order.id).delete()
        OrderItem.query.filter_by(order_id=order.id).delete()
        
        # Удаляем сам заказ
        db.session.delete(order)
        db.session.commit()
        
        flash(f'Заказ #{order_number} пользователя {username} успешно отменен и удален! Товары возвращены на склад.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при отмене заказа: {str(e)}', 'danger')
        
    return redirect(url_for('admin.all_orders'))

@admin_bp.route('/cancel_order/<int:order_id>', methods=['POST'])
def cancel_order(order_id):
    try:
        order = Order.query.get_or_404(order_id)
        for item in order.items:
            item.product.stock += item.quantity
        Notification.query.filter_by(order_id=order.id).delete()
        OrderItem.query.filter_by(order_id=order.id).delete()
        db.session.delete(order)
        db.session.commit()
        flash(f'Заказ #{order.order_number} полностью удален.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка: {str(e)}', 'danger')
    return redirect(url_for('admin.notifications'))

@admin_bp.route('/notifications')
def notifications():
    notifications = Notification.query.filter_by(is_read=False).order_by(Notification.created_at.desc()).all()
    return render_template('admin_notification.html', notifications=notifications)

@admin_bp.route('/mark_notification_read/<int:notification_id>', methods=['POST'])
def mark_notification_read(notification_id):
    try:
        n = Notification.query.get_or_404(notification_id)
        n.is_read = True
        db.session.commit()
        return jsonify({'success': True})
    except:
        return jsonify({'success': False})

@admin_bp.route('/mark_all_notifications_read', methods=['POST'])
def mark_all_notifications_read():
    try:
        Notification.query.filter_by(is_read=False).update({'is_read': True})
        db.session.commit()
        return jsonify({'success': True})
    except:
        return jsonify({'success': False})

@admin_bp.route('/manage_users')
def manage_users():
    users = User.query.all()
    return render_template('manage_users.html', users=users)

@admin_bp.route('/update_user_role/<int:user_id>', methods=['POST'])
def update_user_role(user_id):
    try:
        user = User.query.get_or_404(user_id)
        new_role = request.json.get('role')
        if new_role not in [role.value for role in UserRole]:
            return jsonify({'success': False, 'error': 'Неверная роль'})
        user.role = UserRole(new_role)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Роль обновлена'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})