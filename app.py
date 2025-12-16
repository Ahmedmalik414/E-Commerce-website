from flask import Flask, render_template, request, session, redirect, url_for, jsonify, Response, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
import os
from werkzeug.utils import secure_filename
from datetime import datetime
import logging
from dotenv import load_dotenv
from chatbot import chatting, chatting_stream
from chat_history import add_message, get_history, clear_history
from config import rate_limit, sanitize_input, validate_message
import uuid

# Load environment variables from .env 
load_dotenv()

# Configure logging for production (must be before logger usage)
log_level = os.getenv('LOG_LEVEL', 'INFO').upper()
logging.basicConfig(
    level=getattr(logging, log_level, logging.INFO),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True  # Auto-reload templates

# Production-ready secret key handling
secret_key = os.getenv('SECRET_KEY')
if not secret_key:
    logger.warning("SECRET_KEY not set in environment variables. Using default (INSECURE for production!)")
    secret_key = 'your_secret_key_change_in_production'
app.secret_key = secret_key

# Security headers
@app.after_request
def set_security_headers(response):
    """Add security headers to all responses."""
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    if os.getenv('FLASK_DEBUG', 'False').lower() != 'true':
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    return response


# MySQL Configuration
database_uri = os.getenv('DATABASE_URI')
if not database_uri:
    # Build from individual components if DATABASE_URI is not set
    db_user = os.getenv('DB_USER', 'root')
    db_password = os.getenv('DB_PASSWORD', '')
    db_host = os.getenv('DB_HOST', 'localhost')
    db_name = os.getenv('DB_NAME', 'luxora')
    # Use mysql+pymysql:// for better compatibility
    database_uri = f'mysql+pymysql://{db_user}:{db_password}@{db_host}/{db_name}'
else:
    # If DATABASE_URI is provided, ensure it uses pymysql if it's a mysql:// URI
    if database_uri.startswith('mysql://') and 'pymysql' not in database_uri:
        database_uri = database_uri.replace('mysql://', 'mysql+pymysql://', 1)

app.config['SQLALCHEMY_DATABASE_URI'] = database_uri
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
    
    # Clear chat history when session expires (optional - can be triggered manually)
    # This is handled by the /chat/clear endpoint or can be done on logout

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

# Route to serve default image (prevents 404 errors)
@app.route('/static/uploads/default.jpg')
def default_image():
    """Serve a default placeholder image to prevent 404 errors."""
    try:
        # Try to serve from static/uploads if it exists
        default_path = os.path.join(app.config['UPLOAD_FOLDER'], 'default.jpg')
        if os.path.exists(default_path):
            return send_from_directory(app.config['UPLOAD_FOLDER'], 'default.jpg')
        
        # Return a minimal 1x1 transparent PNG as placeholder
        # This prevents 404 errors while the browser loads the actual placeholder from via.placeholder.com
        transparent_png = (
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
            b'\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00'
            b'\x01\x00\x00\x05\x00\x01\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82'
        )
        response = Response(transparent_png, mimetype='image/png')
        response.headers['Cache-Control'] = 'public, max-age=3600'
        return response
    except Exception as e:
        logger.error(f"Error serving default image: {e}")
        # Return minimal transparent PNG as last resort
        return Response(
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82',
            mimetype='image/png'
        )

# Routes
@app.route('/')
def index():
    products = Product.query.all()
    return render_template('index.html', products=products)

@app.route('/product/<int:id>')
def product(id):
    product = Product.query.get_or_404(id)
    # Ensure image_url has leading slash if it's a local path
    if product.image_url and not product.image_url.startswith('http') and not product.image_url.startswith('/'):
        product.image_url = '/' + product.image_url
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
        admin_password = os.getenv('ADMIN_PASSWORD', 'admin123')
        if password == admin_password:  # Replace with secure auth in production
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
@rate_limit(max_requests=30, window=60)
def chat():
    """Non-streaming chat endpoint."""
    try:
        if not request.is_json:
            return jsonify({"error": "Request must be JSON"}), 400
        
        question = request.json.get("message")
        if not question:
            return jsonify({"error": "No question provided"}), 400
        
        # Sanitize and validate input
        question = sanitize_input(question, max_length=1000)
        is_valid, error_msg = validate_message(question)
        if not is_valid:
            logger.warning(f"Invalid message rejected: {error_msg}")
            return jsonify({"error": error_msg}), 400
        
        # Get or create session ID for chat history
        if 'chat_session_id' not in session:
            session['chat_session_id'] = str(uuid.uuid4())
        
        session_id = session['chat_session_id']
        
        # Save user message to history
        add_message(session_id, 'user', question)
        
        # Get conversation history
        history = get_history(session_id)
        
        logger.info(f"Chat request received from {request.remote_addr}: {question[:50]}...")
        response = chatting(question, history=history)
        
        # Save bot response to history
        add_message(session_id, 'assistant', response)
        
        logger.info("Chat response generated successfully")
        return jsonify({"response": response})
    except Exception as e:
        logger.exception("Error in chat endpoint")
        import pymysql
        error_str = str(e)
        # Check for pymysql ProgrammingError - don't expose technical details
        if isinstance(e, pymysql.err.ProgrammingError) or "ProgrammingError" in error_str or "pymysql" in error_str.lower():
            return jsonify({"error": "I couldn't process your request. Could you please rephrase your question about our products?", "message": "I couldn't process your request. Could you please rephrase your question about our products?"}), 500
        return jsonify({"error": "An error occurred while processing your request. Please try again.", "message": "An error occurred while processing your request. Please try again."}), 500


@app.route("/chat/stream", methods=["POST"])
@rate_limit(max_requests=30, window=60)
def chat_stream():
    """Streaming chat endpoint using Server-Sent Events."""
    try:
        if not request.is_json:
            return jsonify({"error": "Request must be JSON"}), 400
        
        question = request.json.get("message")
        if not question:
            return jsonify({"error": "No question provided"}), 400
        
        # Sanitize and validate input
        question = sanitize_input(question, max_length=1000)
        is_valid, error_msg = validate_message(question)
        if not is_valid:
            logger.warning(f"Invalid message rejected: {error_msg}")
            return jsonify({"error": error_msg}), 400
        
        # Get or create session ID for chat history
        if 'chat_session_id' not in session:
            session['chat_session_id'] = str(uuid.uuid4())
        
        session_id = session['chat_session_id']
        
        # Save user message to history
        add_message(session_id, 'user', question)
        
        # Get conversation history
        history = get_history(session_id)
        
        logger.info(f"Streaming chat request received: {question[:50]}...")
        
        def generate():
            try:
                full_response = ""
                for token in chatting_stream(question, history=history):
                    full_response += token
                    yield f"data: {token}\n\n"
                
                # Save complete bot response to history
                add_message(session_id, 'assistant', full_response)
                
                yield "data: [DONE]\n\n"
            except Exception as e:
                logger.exception("Error in streaming chat")
                import pymysql
                error_str = str(e)
                # Check for pymysql ProgrammingError - don't expose technical details
                if isinstance(e, pymysql.err.ProgrammingError) or "ProgrammingError" in error_str or "pymysql" in error_str.lower():
                    error_msg = "I couldn't process your request. Could you please rephrase your question about our products?"
                else:
                    error_msg = "I'm sorry, I couldn't process your request. Please try asking about our products, prices, or inventory."
                yield f"data: {error_msg}\n\n"
                yield "data: [DONE]\n\n"
        
        return Response(generate(), mimetype='text/event-stream', headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no'
        })
    except Exception as e:
        logger.exception("Error in chat_stream endpoint")
        import pymysql
        error_str = str(e)
        # Check for pymysql ProgrammingError - don't expose technical details
        if isinstance(e, pymysql.err.ProgrammingError) or "ProgrammingError" in error_str or "pymysql" in error_str.lower():
            return jsonify({"error": "I couldn't process your request. Could you please rephrase your question about our products?"}), 500
        return jsonify({"error": "An error occurred while processing your request. Please try again."}), 500


@app.route("/chat/clear", methods=["POST"])
def clear_chat_history():
    """Clear chat history for current session."""
    try:
        if 'chat_session_id' in session:
            session_id = session['chat_session_id']
            clear_history(session_id)
            # Generate new session ID
            session['chat_session_id'] = str(uuid.uuid4())
            return jsonify({"message": "Chat history cleared"})
        return jsonify({"message": "No active chat session"})
    except Exception as e:
        logger.exception("Error clearing chat history")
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
    # Production configuration
    debug_mode = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'  # Default to False for production
    host = os.getenv('FLASK_HOST', '0.0.0.0')
    port = int(os.getenv('FLASK_PORT', 5000))
    use_reloader = os.getenv('FLASK_USE_RELOADER', 'False').lower() == 'true'
    
    # Security: Disable debug mode in production
    if not debug_mode:
        app.config['DEBUG'] = False
        app.config['TESTING'] = False
        logger.info("Running in PRODUCTION mode")
    else:
        logger.warning("Running in DEBUG mode - not recommended for production")
    
    app.run(
        debug=debug_mode, 
        host=host, 
        port=port,
        use_reloader=use_reloader,
        threaded=True  # Enable threading for better concurrency
    )