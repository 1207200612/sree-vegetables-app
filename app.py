# Same as complete_app.py but with PostgreSQL for production
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
from functools import wraps
import json
import os
import time

# Initialize Flask app
app = Flask(__name__)
app.secret_key = 'your_secret_key_here_change_in_production'

# ✅ Switch to PostgreSQL (change YOUR_PASSWORD)
import os

# OLD CODE (around line 11):
# app.config['SQLALCHEMY_DATABASE_URI'] = "postgresql://postgres:1234@localhost/postgres"

# NEW CODE - Replace with this:
if os.environ.get('DATABASE_URL'):
    # Production database (Render will provide this)
    database_url = os.environ.get('DATABASE_URL')
    if database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
else:
    # Local development database
    app.config['SQLALCHEMY_DATABASE_URI'] = "postgresql://postgres:1234@localhost/postgres"

# File upload configuration
UPLOAD_FOLDER = os.path.join('static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf', 'txt'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Ensure directories exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs('static', exist_ok=True)

# Initialize database
db = SQLAlchemy(app)

# ---------------- MODELS ---------------- #
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fullname = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False, unique=True)
    address = db.Column(db.String(200), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    bills = db.relationship('Bill', backref='customer', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<User {self.username}>'

class Owner(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Owner {self.username}>'

class Vegetable(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    price = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f'<Vegetable {self.name}>'

class BillItem(db.Model):
    __tablename__ = 'bill_item'
    id = db.Column(db.Integer, primary_key=True)
    bill_id = db.Column(db.Integer, db.ForeignKey('bill.id'), nullable=False)
    vegetable = db.Column(db.String(100), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)

class Bill(db.Model):
    __tablename__ = 'bill'
    id = db.Column(db.Integer, primary_key=True)
    total = db.Column(db.Float, nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    bill_file = db.Column(db.String(255), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    bill_items = db.relationship('BillItem', backref='bill', lazy=True)
    items = db.Column(db.Text, nullable=False)  # JSON string of items  

    def get_items(self):
        """Safely parse items JSON string"""
        try:
            if isinstance(self.items, str):
                return json.loads(self.items)
            return self.items
        except (json.JSONDecodeError, TypeError):
            return []

    def __repr__(self):
        return f'<Bill {self.id} for User {self.user_id}>'

# ---------------- HELPERS ---------------- #
def login_required(role='customer'):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if 'user_id' not in session and 'owner_id' not in session:
                flash('Login required.')
                return redirect(url_for('login'))
            if role == 'owner' and 'owner_id' not in session:
                flash('Owner access only.')
                return redirect(url_for('login'))
            if role == 'customer' and 'user_id' not in session:
                flash('Customer access only.')
                return redirect(url_for('login'))
            return f(*args, **kwargs)
        return wrapper
    return decorator

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_uploaded_file(file):
    """Safely save uploaded file and return filename"""
    if file and file.filename != '' and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        timestamp = str(int(time.time()))
        name, ext = os.path.splitext(filename)
        filename = f"{name}_{timestamp}{ext}"
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        try:
            file.save(file_path)
            print(f"File saved successfully: {file_path}")  # Debug print
            return filename
        except Exception as e:
            print(f"Error saving file: {e}")
            return None
    return None

# ---------------- ROUTES ---------------- #
@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        uname = request.form['username']
        pwd = request.form['password']
        user = User.query.filter_by(username=uname).first()
        if user and check_password_hash(user.password, pwd):
            session.clear()
            session['user_id'] = user.id
            flash(f'Welcome back, {user.fullname}!')
            return redirect(url_for('customer_dashboard'))
        else:
            flash('Invalid credentials! Please try again.')
    return render_template('login.html')

@app.route('/owner_login', methods=['POST'])
def owner_login():
    uname = request.form['username']
    pwd = request.form['password']
    owner = Owner.query.filter_by(username=uname).first()
    if owner and check_password_hash(owner.password, pwd):
        session.clear()
        session['owner_id'] = owner.id
        flash(f'Welcome, {owner.username}!')
        return redirect(url_for('owner_dashboard'))
    else:
        flash('Invalid owner credentials!')
        return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        fullname = request.form['fullname']
        phone = request.form['phone']
        address = request.form['address']
        username = request.form['username']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        if not all([fullname, phone, address, username, password]):
            flash('All fields are required!')
            return redirect(url_for('register'))
        if password != confirm_password:
            flash('Passwords do not match!')
            return redirect(url_for('register'))
        if len(password) < 6:
            flash('Password must be at least 6 characters long!')
            return redirect(url_for('register'))
        if User.query.filter_by(username=username).first():
            flash('Username already exists!')
            return redirect(url_for('register'))
        if User.query.filter_by(phone=phone).first():
            flash('Phone number already registered!')
            return redirect(url_for('register'))
        hashed_pw = generate_password_hash(password)
        new_user = User(fullname=fullname, phone=phone, address=address, username=username, password=hashed_pw)
        try:
            db.session.add(new_user)
            db.session.commit()
            flash('Account created successfully! Please log in.')
            return redirect(url_for('login'))
        except Exception:
            db.session.rollback()
            flash('Error creating account. Please try again.')
            return redirect(url_for('register'))
    return render_template('register.html')

@app.route('/forgot', methods=['GET', 'POST'])
def forgot():
    if request.method == 'POST':
        username = request.form['username']
        user = User.query.filter_by(username=username).first()
        if not user:
            flash('Username not found!')
            return redirect(url_for('forgot'))
        flash(f'Password reset request for {username}. Contact shop owner.')
        return redirect(url_for('login'))
    return render_template('forgot.html')

@app.route('/logout')
def logout():
    username = None
    if 'user_id' in session:
        user = db.session.get(User, session['user_id'])

        username = user.fullname if user else None
    elif 'owner_id' in session:
        owner = Owner.query.get(session['owner_id'])
        username = owner.username if owner else None
    session.clear()
    flash(f'Goodbye{", " + username if username else ""}! You have been logged out.')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required('customer')
def customer_dashboard():
    user = db.session.get(User, session['user_id'])


    bills = Bill.query.filter_by(user_id=user.id).order_by(Bill.date.desc()).all()
    display_bills = []
    total_amount = 0
    for bill in bills:
        items_list = bill.get_items()
        display_bills.append({
            'id': bill.id,
            'date': bill.date,
            'total': bill.total,
            'items': items_list,
            'bill_file': bill.bill_file
        })
        total_amount += bill.total
    vegetables = Vegetable.query.order_by(Vegetable.name).all()
    return render_template('customer_dashboard.html', user=user, vegetables=vegetables, bills=display_bills, total_amount=total_amount)

@app.route('/owner_dashboard')
@login_required('owner')
def owner_dashboard():
    customers = User.query.order_by(User.fullname).all()
    vegetables = Vegetable.query.order_by(Vegetable.name).all()
    total_customers = User.query.count()
    total_bills = Bill.query.count()
    total_revenue = db.session.query(db.func.sum(Bill.total)).scalar() or 0
    return render_template('owner_dashboard.html', customers=customers, vegetables=vegetables, total_customers=total_customers, total_bills=total_bills, total_revenue=total_revenue)

@app.route('/owner_vegs', methods=['POST'])
@login_required('owner')
def owner_vegs():
    name = request.form['name'].strip()
    price_str = request.form['price']
    try:
        price = float(price_str)
        if price < 0:
            flash('Price cannot be negative!')
            return redirect(url_for('owner_dashboard'))
    except ValueError:
        flash('Invalid price format!')
        return redirect(url_for('owner_dashboard'))
    if not name:
        flash('Vegetable name is required!')
        return redirect(url_for('owner_dashboard'))
    veg = Vegetable.query.filter_by(name=name).first()
    if veg:
        old_price = veg.price
        veg.price = price
        flash(f'Updated {name} price from ₹{old_price} to ₹{price}')
    else:
        veg = Vegetable(name=name, price=price)
        db.session.add(veg)
        flash(f'Added new vegetable: {name} at ₹{price}/kg')
    try:
        db.session.commit()
    except:
        db.session.rollback()
        flash('Error updating vegetable. Please try again.')
    return redirect(url_for('owner_dashboard'))

@app.route('/delete_vegetable/<int:veg_id>')
@login_required('owner')
def delete_vegetable(veg_id):
    veg = Vegetable.query.get_or_404(veg_id)
    try:
        db.session.delete(veg)
        db.session.commit()
        flash(f'Deleted vegetable: {veg.name}')
    except:
        db.session.rollback()
        flash('Error deleting vegetable.')
    return redirect(url_for('owner_dashboard'))

@app.route('/owner_bill/<int:customer_id>', methods=['GET', 'POST'])
@login_required('owner')
def upload_bill(customer_id):
    customer = User.query.get_or_404(customer_id)
    vegetables = Vegetable.query.order_by(Vegetable.name).all()
    
    if request.method == 'POST':
        print("Processing bill upload...")  # Debug
        
        items = []
        total = 0
        for veg in vegetables:
            qty_str = request.form.get(f'veg_{veg.id}', '0')
            try:
                qty = float(qty_str or 0)
                if qty > 0:
                    item_total = veg.price * qty
                    total += item_total
                    items.append({
                        'name': veg.name, 
                        'price': veg.price, 
                        'qty': qty, 
                        'total': item_total
                    })
            except (ValueError, TypeError):
                continue
        
        if not items:
            flash('Please add at least one item to the bill!')
            return render_template('upload_bill.html', customer=customer, vegetables=vegetables)
        
        bill_file = None
        file = request.files.get('bill_file')
        if file and file.filename:
            bill_file = save_uploaded_file(file)
            if not bill_file:
                flash('Error uploading file! Please try again.')
                return render_template('upload_bill.html', customer=customer, vegetables=vegetables)
        
        bill = Bill(
            user_id=customer.id, 
            items=json.dumps(items), 
            total=round(total, 2), 
            bill_file=bill_file
        )
        
        try:
            db.session.add(bill)
            db.session.commit()
            flash(f'Bill uploaded successfully for {customer.fullname}! Total: ₹{total:.2f}')
            return redirect(url_for('owner_dashboard'))
        except Exception as e:
            db.session.rollback()
            print(f"Database error: {e}")
            flash('Error saving bill! Please try again.')
    
    return render_template('upload_bill.html', customer=customer, vegetables=vegetables)

@app.route('/view_customer_bills/<int:customer_id>')
@login_required('owner')
def view_customer_bills(customer_id):
    customer = User.query.get_or_404(customer_id)
    bills = Bill.query.filter_by(user_id=customer_id).order_by(Bill.date.desc()).all()
    display_bills = []
    total_amount = 0
    for bill in bills:
        items_list = bill.get_items()
        display_bills.append({
            'id': bill.id,
            'date': bill.date,
            'total': bill.total,
            'items': items_list,
            'bill_file': bill.bill_file
        })
        total_amount += bill.total
    return render_template('customer_bills.html', customer=customer, bills=display_bills, total_amount=total_amount)

# Keep only ONE delete_bill route
@app.route('/delete_bill/<int:bill_id>')
@login_required('owner')
def delete_bill(bill_id):
    bill = Bill.query.get_or_404(bill_id)
    customer_id = bill.user_id
    if bill.bill_file:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], bill.bill_file)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                print(f"Deleted file: {file_path}")
            except Exception as e:
                print(f"Error deleting file: {e}")
    try:
        db.session.delete(bill)
        db.session.commit()
        flash('Bill deleted successfully!')
    except:
        db.session.rollback()
        flash('Error deleting bill!')
    return redirect(url_for('view_customer_bills', customer_id=customer_id))

# Second delete_bill route renamed
@app.route('/delete_bill_post/<int:bill_id>', methods=['POST'])
def delete_bill_route(bill_id):
    bill = Bill.query.get_or_404(bill_id)
    if bill.bill_file:
        try:
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], bill.bill_file)
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            print(f"Error deleting file: {e}")
    db.session.delete(bill)
    db.session.commit()
    flash('Bill deleted successfully!', 'success')
    return redirect(url_for('owner_dashboard'))

@app.route('/delete_customer/<int:user_id>', methods=['POST'])
def delete_customer(user_id):
    user = User.query.get(user_id)
    if user:
        db.session.delete(user)
        db.session.commit()
        flash(f"Customer '{user.fullname}' deleted successfully!", "success")
    else:
        flash("Customer not found!", "error")
    return redirect(url_for('owner_dashboard'))

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    """Serve uploaded files"""
    try:
        print(f"Serving file: {filename}")
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        if os.path.exists(file_path):
            return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
        else:
            flash('File not found!')
            return redirect(url_for('owner_dashboard'))
    except Exception as e:
        print(f"Error serving file: {e}")
        flash('Error loading file!')
        return redirect(url_for('owner_dashboard'))

@app.errorhandler(404)
def not_found(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('500.html'), 500

def init_database():
    with app.app_context():
        db.create_all()
        if not Owner.query.filter_by(username='owner').first():
            owner = Owner(username='owner', password=generate_password_hash('owner123'))
            db.session.add(owner)
        if not Owner.query.filter_by(username='Akana MuraliKrishna').first():
            owner2 = Owner(username='Akana MuraliKrishna', password=generate_password_hash('9948584848'))
            db.session.add(owner2)
        for name, price in [('Tomato', 30), ('Onion', 25), ('Potato', 20), ('Carrot', 35), ('Cabbage', 15)]:
            if not Vegetable.query.filter_by(name=name).first():
                veg = Vegetable(name=name, price=price)
                db.session.add(veg)
        db.session.commit()
        print("✅ Database initialized!")


if __name__ == '__main__':
    init_database()
    # For production deployment
    port = int(os.environ.get('PORT', 5000))
    debug_mode = os.environ.get('FLASK_ENV') != 'production'
    print("🚀 Starting Sree Venkateswara Vegetables application")
    print("🌐 Visit: http://localhost:5000" if debug_mode else "🌐 Production mode")
    print("👤 Owner login: owner/owner123 or Akana MuraliKrishna/9948584848")
    app.run(host='0.0.0.0', port=port, debug=debug_mode)