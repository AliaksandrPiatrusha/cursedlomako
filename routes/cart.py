from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models import db, Product, CartItem, Order, OrderItem, Address, Notification, OrderStatus, UserRole, User
from utils import generate_order_number
import re

cart_bp = Blueprint('cart', __name__)

@cart_bp.route('/cart')
@login_required
def cart():
    try:
        cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
        total = sum(float(item.product.price) * item.quantity for item in cart_items)
        return render_template('cart.html', cart_items=cart_items, total=total, cart_count=len(cart_items))
    except Exception as e:
        flash('Произошла ошибка при загрузке корзины', 'danger')
        return render_template('cart.html', cart_items=[], total=0, cart_count=0)

@cart_bp.route('/add_to_cart/<int:product_id>')
@login_required
def add_to_cart(product_id):
    try:
        product = Product.query.get_or_404(product_id)
        if product.stock <= 0:
            flash('Этот товар временно отсутствует на складе', 'warning')
            return redirect(request.referrer or url_for('main.index'))
        
        cart_item = CartItem.query.filter_by(user_id=current_user.id, product_id=product_id).first()
        if cart_item:
            if cart_item.quantity >= product.stock:
                flash('Нельзя добавить больше товара, чем есть в наличии', 'warning')
                return redirect(request.referrer or url_for('main.index'))
            cart_item.quantity += 1
        else:
            cart_item = CartItem(user_id=current_user.id, product_id=product_id, quantity=1)
            db.session.add(cart_item)
        
        db.session.commit()
        flash(f'"{product.name}" добавлен в корзину! 🛒', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Произошла ошибка при добавлении товара в корзину', 'danger')
    return redirect(request.referrer or url_for('main.index'))

@cart_bp.route('/remove_from_cart/<int:cart_item_id>')
@login_required
def remove_from_cart(cart_item_id):
    try:
        cart_item = CartItem.query.get_or_404(cart_item_id)
        if cart_item.user_id != current_user.id:
            flash('Доступ запрещен', 'danger')
            return redirect(url_for('cart.cart'))
        
        product_name = cart_item.product.name
        db.session.delete(cart_item)
        db.session.commit()
        flash(f'"{product_name}" удален из корзины', 'info')
    except Exception as e:
        db.session.rollback()
        flash('Произошла ошибка при удалении товара из корзины', 'danger')
    return redirect(url_for('cart.cart'))

@cart_bp.route('/update_cart_quantity/<int:cart_item_id>', methods=['POST'])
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
            return jsonify({'success': True, 'removed': True, 'message': 'Товар удален из корзины'})
        
        if new_quantity > cart_item.product.stock:
            return jsonify({'success': False, 'error': f'Недостаточно товара на складе. Доступно: {cart_item.product.stock} шт.'})
        
        cart_item.quantity = new_quantity
        db.session.commit()
        return jsonify({'success': True, 'quantity': cart_item.quantity})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Произошла ошибка'})

@cart_bp.route('/clear_cart')
@login_required
def clear_cart():
    try:
        deleted_count = CartItem.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()
        flash(f'Корзина очищена. Удалено товаров: {deleted_count}', 'info')
    except Exception as e:
        db.session.rollback()
        flash('Произошла ошибка при очистке корзины', 'danger')
    return redirect(url_for('cart.cart'))

@cart_bp.route('/checkout')
@login_required
def checkout():
    try:
        cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
        if not cart_items:
            flash('Ваша корзина пуста. Добавьте товары перед оформлением заказа.', 'warning')
            return redirect(url_for('cart.cart'))
        
        total = sum(float(item.product.price) * item.quantity for item in cart_items)
        for item in cart_items:
            if item.quantity > item.product.stock:
                flash(f'Недостаточно товара "{item.product.name}" на складе. Доступно: {item.product.stock} шт.', 'danger')
                return redirect(url_for('cart.cart'))
        
        return render_template('checkout.html', cart_items=cart_items, total=total, cart_count=len(cart_items))
    except Exception as e:
        flash('Произошла ошибка при загрузке страницы оформления заказа', 'danger')
        return redirect(url_for('cart.cart'))

@cart_bp.route('/place_order', methods=['POST'])
@login_required
def place_order():
    try:
        cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
        if not cart_items:
            flash('Ваша корзина пуста', 'warning')
            return redirect(url_for('cart.cart'))
        
        first_name = request.form.get('first_name', current_user.first_name)
        last_name = request.form.get('last_name', current_user.last_name)
        phone = request.form.get('phone', '')
        delivery_type = request.form.get('delivery_type', 'pickup')
        notes = request.form.get('notes', '')
        
        def validate_phone(phone_number):
            cleaned = re.sub(r'[\s\-\(\)]', '', phone_number)
            pattern = r'^(?:\+375|375|80|\+7|7|8)(29|33|44|25|9\d{2})\d{7}$'
            return bool(re.match(pattern, cleaned))
        
        if not phone or not validate_phone(phone):
            flash('Пожалуйста, введите корректный номер телефона.', 'danger')
            return redirect(url_for('cart.checkout'))
        
        current_user.first_name = first_name
        current_user.last_name = last_name
        current_user.phone = phone
        
        shipping_address = None
        if delivery_type == 'delivery':
            city = request.form.get('city', '')
            street = request.form.get('street', '')
            building = request.form.get('building', '')
            apartment = request.form.get('apartment', '')
            postal_code = request.form.get('postal_code', '')
            
            if city and street and building:
                address = Address(
                    user_id=current_user.id, title='Доставка заказа', country='Беларусь',
                    city=city, street=street, building=building, apartment=apartment, postal_code=postal_code
                )
                db.session.add(address)
                db.session.flush()
                shipping_address = address.id
        
        total_amount = sum(float(item.product.price) * item.quantity for item in cart_items)
        order = Order(
            order_number=generate_order_number(), user_id=current_user.id,
            status=OrderStatus.PENDING, total_amount=total_amount,
            shipping_address_id=shipping_address, notes=notes or f'Способ получения: {delivery_type}'
        )
        db.session.add(order)
        db.session.flush()
        
        for cart_item in cart_items:
            order_item = OrderItem(
                order_id=order.id, product_id=cart_item.product_id, quantity=cart_item.quantity,
                unit_price=float(cart_item.product.price),
                total_price=float(cart_item.product.price) * cart_item.quantity
            )
            db.session.add(order_item)
            cart_item.product.stock -= cart_item.quantity
        
        CartItem.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()
        flash(f'Заказ №{order.order_number} успешно оформлен!', 'success')
        return redirect(url_for('cart.my_orders'))
        
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при оформлении заказа: {str(e)}', 'danger')
        return redirect(url_for('cart.checkout'))

@cart_bp.route('/my_orders')
@login_required
def my_orders():
    try:
        if current_user.role == UserRole.ADMIN:
            orders = Order.query.order_by(Order.created_at.desc()).all()
        else:
            orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
        return render_template('my_order.html', orders=orders, OrderStatus=OrderStatus)
    except Exception as e:
        flash('Ошибка при загрузке заказов', 'danger')
        return render_template('my_order.html', orders=[])

@cart_bp.route('/request_order_cancel/<int:order_id>', methods=['POST'])
@login_required
def request_order_cancel(order_id):
    try:
        order = Order.query.get_or_404(order_id)
        if order.user_id != current_user.id:
            flash('Этот заказ вам не принадлежит', 'danger')
            return redirect(url_for('cart.my_orders'))
        
        if order.status.value not in ['pending', 'processing']:
            flash('Невозможно отменить заказ в текущем статусе', 'danger')
            return redirect(url_for('cart.my_orders'))
        
        admin_users = User.query.filter_by(role=UserRole.ADMIN).all()
        for admin in admin_users:
            notification = Notification(
                user_id=admin.id, order_id=order.id, notification_type='cancel_request',
                message=f'Пользователь {current_user.username} запросил отмену заказа #{order.order_number}.'
            )
            db.session.add(notification)
        
        db.session.commit()
        flash('Запрос на отмену заказа отправлен администраторам', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при отправке запроса: {str(e)}', 'danger')
    return redirect(url_for('cart.my_orders'))