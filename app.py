import os
from flask import Flask, render_template, redirect, url_for, request, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from models import db, User, Order, OrderItem, FavoritePizza
import random

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///pizza_petes.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Pricing Logic
PRICES = {
    'size': {'Small': 8.99, 'Medium': 10.99, 'Large': 12.99, 'X-Large': 14.99},
    'crust': {'Thin Crust': 0.0, 'Regular': 0.0, 'Deep Dish': 2.00, 'Stuffed Crust': 3.00},
    'topping': 1.50
}

ALL_TOPPINGS = ['Pepperoni', 'Mushrooms', 'Onions', 'Sausage', 'Bacon', 'Extra Cheese', 'Black Olives', 'Green Peppers', 'Pineapple', 'Spinach']

def calculate_pizza_price(size, crust, toppings_list, qty):
    base_price = PRICES['size'].get(size, 10.99)
    crust_price = PRICES['crust'].get(crust, 0.0)
    toppings_price = len(toppings_list) * PRICES['topping']
    return round((base_price + crust_price + toppings_price) * qty, 2)

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        email = request.form.get('email')
        address = request.form.get('address')
        city = request.form.get('city')
        state = request.form.get('state')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        user = User.query.filter_by(email=email).first()
        if user:
            flash('Email address already exists')
            return redirect(url_for('register'))

        if password != confirm_password:
            flash('Passwords do not match')
            return redirect(url_for('register'))

        new_user = User(
            first_name=first_name, last_name=last_name, email=email,
            address=address, city=city, state=state,
            password=generate_password_hash(password, method='pbkdf2:sha256')
        )
        db.session.add(new_user)
        db.session.commit()

        login_user(new_user)
        return redirect(url_for('home'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        remember = True if request.form.get('remember') else False

        user = User.query.filter_by(email=email).first()

        if not user or not check_password_hash(user.password, password):
            flash('Please check your login details and try again.')
            return redirect(url_for('login'))

        login_user(user, remember=remember)
        return redirect(url_for('home'))

    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/home')
@login_required
def home():
    cart = session.get('cart', [])
    return render_template('home.html', cart_count=len(cart))

@app.route('/craft_pizza', methods=['GET', 'POST'])
@login_required
def craft_pizza():
    if request.method == 'POST':
        method = request.form.get('method')
        size = request.form.get('size')
        crust = request.form.get('crust')
        qty = int(request.form.get('qty', 1))
        toppings = request.form.getlist('toppings')
        
        price = calculate_pizza_price(size, crust, toppings, qty)
        
        cart = session.get('cart', [])
        cart.append({
            'method': method,
            'size': size,
            'crust': crust,
            'qty': qty,
            'toppings': toppings,
            'price': price
        })
        session['cart'] = cart
        flash('Pizza added to order!')
        return redirect(url_for('craft_pizza'))
        
    cart = session.get('cart', [])
    return render_template('craft_pizza.html', all_toppings=ALL_TOPPINGS, cart_count=len(cart))

@app.route('/surprise_me')
@login_required
def surprise_me():
    method = random.choice(['CarryOut', 'Delivery'])
    size = random.choice(list(PRICES['size'].keys()))
    crust = random.choice(list(PRICES['crust'].keys()))
    num_toppings = random.randint(1, 4)
    toppings = random.sample(ALL_TOPPINGS, num_toppings)
    qty = 1
    
    price = calculate_pizza_price(size, crust, toppings, qty)
    
    cart = session.get('cart', [])
    cart.append({
        'method': method,
        'size': size,
        'crust': crust,
        'qty': qty,
        'toppings': toppings,
        'price': price
    })
    session['cart'] = cart
    flash('A surprise pizza was added to your order!')
    return redirect(url_for('cart'))

@app.route('/cart', methods=['GET', 'POST'])
@login_required
def cart():
    cart = session.get('cart', [])
    total = sum(item['price'] for item in cart)
    
    if request.method == 'POST':
        if not cart:
            flash('Your order is empty!')
            return redirect(url_for('cart'))
            
        new_order = Order(user_id=current_user.id, total_price=total)
        db.session.add(new_order)
        db.session.commit()
        
        for item in cart:
            order_item = OrderItem(
                order_id=new_order.id,
                method=item['method'],
                size=item['size'],
                crust=item['crust'],
                quantity=item['qty'],
                toppings=",".join(item['toppings']),
                price=item['price']
            )
            db.session.add(order_item)
        
        db.session.commit()
        session.pop('cart', None)
        flash('Order placed successfully!')
        return redirect(url_for('account'))
        
    return render_template('cart.html', cart=cart, total=total, cart_count=len(cart))

@app.route('/clear_cart')
@login_required
def clear_cart():
    session.pop('cart', None)
    return redirect(url_for('cart'))

@app.route('/account', methods=['GET', 'POST'])
@login_required
def account():
    if request.method == 'POST':
        current_user.first_name = request.form.get('first_name')
        current_user.last_name = request.form.get('last_name')
        current_user.email = request.form.get('email')
        current_user.address = request.form.get('address')
        current_user.city = request.form.get('city')
        current_user.state = request.form.get('state')
        db.session.commit()
        flash('Account info updated!')
        return redirect(url_for('account'))

    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.order_date.desc()).all()
    favorites = FavoritePizza.query.filter_by(user_id=current_user.id).all()
    
    cart = session.get('cart', [])
    return render_template('account.html', user=current_user, orders=orders, favorites=favorites, cart_count=len(cart))

@app.route('/save_favorite/<int:item_id>', methods=['POST'])
@login_required
def save_favorite(item_id):
    order_item = OrderItem.query.get_or_404(item_id)
    # Check if already a favorite
    existing = FavoritePizza.query.filter_by(
        user_id=current_user.id, size=order_item.size, crust=order_item.crust, toppings=order_item.toppings
    ).first()
    
    if not existing:
        fav = FavoritePizza(
            user_id=current_user.id,
            method=order_item.method,
            size=order_item.size,
            crust=order_item.crust,
            toppings=order_item.toppings
        )
        db.session.add(fav)
        db.session.commit()
        flash('Added to favorites!')
    else:
        db.session.delete(existing)
        db.session.commit()
        flash('Removed from favorites!')
        
    return redirect(url_for('account'))

@app.route('/reorder_fave/<int:fave_id>')
@login_required
def reorder_fave(fave_id):
    fave = FavoritePizza.query.get_or_404(fave_id)
    if fave.user_id != current_user.id:
        return redirect(url_for('home'))
        
    toppings_list = fave.toppings.split(',') if fave.toppings else []
    price = calculate_pizza_price(fave.size, fave.crust, toppings_list, 1)
    
    cart = session.get('cart', [])
    cart.append({
        'method': fave.method,
        'size': fave.size,
        'crust': fave.crust,
        'qty': 1,
        'toppings': toppings_list,
        'price': price
    })
    session['cart'] = cart
    flash('Favorite pizza added to order!')
    return redirect(url_for('cart'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
