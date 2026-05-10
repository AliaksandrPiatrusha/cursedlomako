from flask import Blueprint, render_template, request, send_from_directory, redirect, url_for
from flask_login import login_required, current_user
from models import Product, Category, Order

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    category_id = request.args.get('category_id', type=int)
    search = request.args.get('search', '')
    query = Product.query.filter_by(is_active=True)
    if category_id:
        query = query.filter_by(category_id=category_id)
    if search:
        query = query.filter(Product.name.ilike(f'%{search}%'))
    
    products = query.all()
    categories = Category.query.all()
    return render_template('index.html', products=products, categories=categories)

@main_bp.route('/product/<int:product_id>')
def product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    return render_template('product.html', product=product)

@main_bp.route('/profile')
@login_required
def profile():
    user_orders = Order.query.filter_by(user_id=current_user.id).limit(5).all()
    return render_template('profile.html', user_orders=user_orders)

@main_bp.route('/static/uploads/<path:filename>')
def serve_uploaded_file(filename):
    return send_from_directory('static/uploads', filename)