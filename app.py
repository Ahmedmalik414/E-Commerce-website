from flask import Flask, render_template, request, session, redirect, url_for, jsonify, Response
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
import os
from werkzeug.utils import secure_filename
from datetime import datetime
import logging
from chatbot import chatting

app = Flask(__name__)
app.secret_key = 'your_secret_key'  # Change to a secure key in production

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# MySQL Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql://root:03345265362@localhost/luxora'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Upload Configuration
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# Initialize Database
db = SQLAlchemy(app)
migrate = Migrate(app, db)

# Only clear user-related session data, preserve cart
@app.before_request
def clear_session():
    if 'loggedin' not in session:
        session.pop('loggedin', None)
        session.pop('user_id', None)

# Models
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)

    def __repr__(self):
        return f'<User {self.username}>'

class Product(db.Model):
    __tablename__ = 'products'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price = db.Column(db.Float, nullable=False)
    image_url = db.Column(db.String(255), nullable=False)
    date_added = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def __repr__(self):
        return f'<Product {self.name}>'

class Order(db.Model):
    __tablename__ = 'orders'
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    address = db.Column(db.Text, nullable=False)
    phone_number = db.Column(db.String(20), nullable=False)
    total_charges = db.Column(db.Float, nullable=False)
    date_added = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def __repr__(self):
        return f'<Order {self.id}>'

class OrderItem(db.Model):
    __tablename__ = 'order_items'
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    product_name = db.Column(db.String(255), nullable=False)
    price = db.Column(db.Float, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)

    def __repr__(self):
        return f'<OrderItem {self.product_name}>'

# Routes
@app.route('/')
def index():
    products = Product.query.all()
    return render_template('index.html', products=products)

@app.route('/product/<int:id>')
def product(id):
    product = Product.query.get_or_404(id)
    return render_template('product.html', product=product)

@app.route('/cart')
def cart():
    cart_items = session.get('cart', [])
    products = Product.query.filter(Product.id.in_([item['id'] for item in cart_items])).all()
    cart_products = []
    total_charges = 0
    for item in cart_items:
        product = next((p for p in products if p.id == item['id']), None)
        if product:
            cart_products.append({'product': product, 'quantity': item['quantity']})
            total_charges += product.price * item['quantity']
    return render_template('cart.html', cart_products=cart_products, total_charges=total_charges)

@app.route('/add_to_cart/<int:id>', methods=['POST'])
def add_to_cart(id):
    product = Product.query.get_or_404(id)
    cart = session.get('cart', [])
    for item in cart:
        if item['id'] == id:
            item['quantity'] += 1
            break
    else:
        cart.append({'id': id, 'quantity': 1})
    session['cart'] = cart
    return jsonify({'message': f'{product.name} added to cart!'})

@app.route('/remove_from_cart/<int:id>', methods=['POST'])
def remove_from_cart(id):
    cart = session.get('cart', [])
    session['cart'] = [item for item in cart if item['id'] != id]
    return jsonify({'message': 'Item removed from cart'})

@app.route('/admin')
def admin():
    if 'loggedin' not in session or not session['loggedin']:
        return redirect(url_for('login'))
    products = Product.query.all()
    return render_template('admin.html', products=products)

@app.route('/orders')
def orders():
    if 'loggedin' not in session or not session['loggedin']:
        return redirect(url_for('login'))
    try:
        all_orders = Order.query.all()
        order_data = []

        for order in all_orders:
            items = OrderItem.query.filter_by(order_id=order.id).all()
            order_data.append({
                'order': order,
                'items': items
            })

        return render_template('orders.html', order_data=order_data)
    except Exception as e:
        logger.exception("Error retrieving orders")
        return f"Error retrieving orders: {e}", 500


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        password = request.form['password']
        if password == 'admin123':  # Replace with secure auth in production
            session['loggedin'] = True
            session['user_id'] = 1
            return redirect(url_for('admin'))
        return render_template('login.html', error='Incorrect password')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/admin/add', methods=['POST'])
def add_product():
    if 'loggedin' not in session or not session['loggedin']:
        return 'Unauthorized', 401
    try:
        # Get form data
        name = request.form.get('name')
        description = request.form.get('description')
        price = float(request.form.get('price'))
        date_added = datetime.strptime(request.form.get('date_added'), '%Y-%m-%d')

        # Validate form inputs
        if not all([name, description, price, date_added]):
            return 'All fields are required', 400

        # Handle file upload
        if 'image' not in request.files:
            logger.error('No image field in request.files')
            return 'No image uploaded', 400

        file = request.files['image']
        if file.filename == '':
            logger.warning('No file selected for upload')
            image_url = 'https://via.placeholder.com/300'  # Default image
        else:
            filename = secure_filename(file.filename)
            if not filename:  # Ensure filename is valid after sanitization
                logger.error('Invalid filename after sanitization')
                return 'Invalid filename', 400
            upload_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            logger.debug(f'Saving file to: {upload_path}')
            file.save(upload_path)
            image_url = f'static/uploads/{filename}'  # Store full path for templates

        # Create product
        product = Product(
            name=name,
            description=description,
            price=price,
            image_url=image_url,
            date_added=date_added
        )
        db.session.add(product)
        db.session.commit()
        logger.info(f'Product {name} added successfully')
        return redirect(url_for('admin'))

    except ValueError as e:
        db.session.rollback()
        logger.error(f'Value error: {str(e)}')
        return f'Invalid input: {str(e)}', 400
    except Exception as e:
        db.session.rollback()
        logger.error(f'Error adding product: {str(e)}')
        return f'Error adding product: {str(e)}', 500

@app.route('/admin/delete/<int:id>', methods=['POST'])
def delete_product(id):
    if 'loggedin' not in session or not session['loggedin']:
        return 'Unauthorized', 401
    try:
        product = Product.query.get_or_404(id)
        db.session.delete(product)
        db.session.commit()
        return redirect(url_for('admin'))
    except Exception as e:
        db.session.rollback()
        return f"Error deleting product: {e}", 500

@app.route('/checkout', methods=['POST'])
def checkout():
    try:
        cart = session.get('cart', [])
        if not cart:
            return redirect(url_for('cart'))
        total_charges = sum(item['quantity'] * Product.query.get(item['id']).price for item in cart)
        full_name = request.form.get('full_name')
        email = request.form.get('email')
        address = request.form.get('address')
        phone_number = request.form.get('phone_number')
        if not all([full_name, email, address, phone_number]):
            return "Please fill all fields", 400
        order = Order(
            full_name=full_name,
            email=email,
            address=address,
            phone_number=phone_number,
            total_charges=total_charges
        )
        db.session.add(order)
        db.session.flush()  # Get order.id before committing
        for item in cart:
            product = Product.query.get(item['id'])
            if product:
                order_item = OrderItem(
                    order_id=order.id,
                    product_id=product.id,
                    product_name=product.name,
                    price=product.price,
                    quantity=item['quantity']
                )
                db.session.add(order_item)
        db.session.commit()
        session.pop('cart', None)
        return redirect(url_for('index'))
    except Exception as e:
        db.session.rollback()
        logger.error(f"Checkout error: {str(e)}")
        return f"Error during checkout: {str(e)}", 500
 
@app.route("/chat", methods=["POST"])
def chat():
    try:
        question = request.json.get("message")
        if not question:
            return jsonify({"error": "No question provided"}), 400
        response = chatting(question)
        return jsonify({"response": response})
    except Exception as e:
        return jsonify({"error": str(e)}), 500



@app.route('/seller')
def seller():
    return render_template('seller.html') 


# Add this route at the bottom of your app.py
@app.route('/delete_order/<int:order_id>', methods=['POST'])
def delete_order(order_id):
    if 'loggedin' not in session or not session['loggedin']:
        return redirect(url_for('login'))
    try:
        # Delete associated order items first
        OrderItem.query.filter_by(order_id=order_id).delete()
        
        # Then delete the order itself
        order = Order.query.get_or_404(order_id)
        db.session.delete(order)
        db.session.commit()

        logger.info(f"Order {order_id} deleted successfully.")
        return redirect(url_for('orders'))

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error deleting order {order_id}: {str(e)}")
        return f"Error deleting order: {str(e)}", 500

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)