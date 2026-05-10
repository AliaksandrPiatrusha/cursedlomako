from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models import db, Product, CartItem, Order, OrderItem, Address, Notification, OrderStatus
from utils import generate_order_number
import re

cart_bp = Blueprint('cart', __name__)

@cart_bp.route('/cart')
@login_required
def cart():
    cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
    total = sum(float(item.product.price) * item.quantity for item in cart_items)
    return render_template('cart.html', cart_items=cart_items, total=total)

@cart_bp.route('/add_to_cart/<int:product_id>')
@login_required
def add_to_cart(product_id):
    product = Product.query.get_or_404(product_id)
    if product.stock <= 0:
        flash('Товара нет в наличии', 'warning')
        return redirect(request.referrer or url_for('main.index'))
    
    item = CartItem.query.filter_by(user_id=current_user.id, product_id=product_id).first()
    if item:
        if item.quantity < product.stock:
            item.quantity += 1
        else:
            flash('Достигнут лимит наличия на складе', 'warning')
            return redirect(url_for('cart.cart'))
    else:
        item = CartItem(user_id=current_user.id, product_id=product_id, quantity=1)
        db.session.add(item)
    
    db.session.commit()
    flash(f'"{product.name}" в корзине', 'success')
    return redirect(request.referrer or url_for('main.index'))

@cart_bp.route('/update_cart_quantity/<int:cart_item_id>', methods=['POST'])
@login_required
def update_cart_quantity(cart_item_id):
    item = CartItem.query.get_or_404(cart_item_id)
    new_qty = request.json.get('quantity', 1)
    
    if new_qty < 1:
        db.session.delete(item)
        db.session.commit()
        return jsonify({'success': True, 'removed': True})
    
    if new_qty > item.product.stock:
        return jsonify({'success': False, 'error': 'Недостаточно на складе'})
    
    item.quantity = new_qty
    db.session.commit()
    return jsonify({'success': True})

@cart_bp.route('/checkout')
@login_required
def checkout():
    cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
    if not cart_items:
        return redirect(url_for('cart.cart'))
    total = sum(float(item.product.price) * item.quantity for item in cart_items)
    return render_template('checkout.html', cart_items=cart_items, total=total)

@cart_bp.route('/place_order', methods=['POST'])
@login_required
def place_order():
    cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
    phone = request.form.get('phone', '')
    
    # Базовая валидация телефона
    if not re.match(r'^\+?375\d{9}$', re.sub(r'\D', '', phone)):
        flash('Введите корректный номер телефона (+375...)', 'danger')
        return redirect(url_for('cart.checkout'))

    order = Order(
        order_number=generate_order_number(),
        user_id=current_user.id,
        status=OrderStatus.PENDING,
        total_amount=sum(float(i.product.price) * i.quantity for i in cart_items),
        notes=request.form.get('notes', '')
    )
    db.session.add(order)
    db.session.flush()

    for item in cart_items:
        order_item = OrderItem(
            order_id=order.id, product_id=item.product_id,
            quantity=item.quantity, unit_price=item.product.price,
            total_price=item.product.price * item.quantity
        )
        item.product.stock -= item.quantity
        db.session.add(order_item)

    CartItem.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    flash(f'Заказ #{order.order_number} оформлен!', 'success')
    return redirect(url_for('cart.my_orders'))

@cart_bp.route('/my_orders')
@login_required
def my_orders():
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template('my_order.html', orders=orders)