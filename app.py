# Same as complete_app.py but with Supabase integration
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory, jsonify
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
from functools import wraps
import json
import os
import time
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Supabase client setup
from supabase_client import get_supabase_client

# Initialize Flask app
app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'your_secret_key_here_change_in_production')
CORS(app)

# Get Supabase client
supabase = get_supabase_client()

# File upload configuration
UPLOAD_FOLDER = os.path.join('static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf', 'txt'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Ensure directories exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs('static', exist_ok=True)

# ---------------- SUPABASE HELPER FUNCTIONS ---------------- #
def create_tables():
    """Create tables in Supabase if they don't exist"""
    try:
        # Users table
        users_sql = """
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            fullname VARCHAR(100) NOT NULL,
            phone VARCHAR(20) UNIQUE NOT NULL,
            address VARCHAR(200) NOT NULL,
            username VARCHAR(50) UNIQUE NOT NULL,
            password VARCHAR(200) NOT NULL,
            created_at TIMESTAMP DEFAULT NOW()
        );
        """
        
        # Owners table
        owners_sql = """
        CREATE TABLE IF NOT EXISTS owners (
            id SERIAL PRIMARY KEY,
            username VARCHAR(50) UNIQUE NOT NULL,
            password VARCHAR(200) NOT NULL,
            created_at TIMESTAMP DEFAULT NOW()
        );
        """
        
        # Vegetables table
        vegetables_sql = """
        CREATE TABLE IF NOT EXISTS vegetables (
            id SERIAL PRIMARY KEY,
            name VARCHAR(50) UNIQUE NOT NULL,
            price FLOAT NOT NULL,
            created_at TIMESTAMP DEFAULT NOW(),
            updated_at TIMESTAMP DEFAULT NOW()
        );
        """
        
        # Bills table
        bills_sql = """
        CREATE TABLE IF NOT EXISTS bills (
            id SERIAL PRIMARY KEY,
            user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
            total FLOAT NOT NULL,
            date TIMESTAMP DEFAULT NOW(),
            bill_file VARCHAR(255),
            items TEXT NOT NULL
        );
        """
        
        # Execute table creation (you might need to run these manually in Supabase SQL editor)
        print("✅ Table schemas ready for Supabase")
        
    except Exception as e:
        print(f"Error creating tables: {e}")

def get_user_by_username(username):
    """Get user by username from Supabase"""
    try:
        response = supabase.table('users').select('*').eq('username', username).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Error fetching user: {e}")
        return None

def get_owner_by_username(username):
    """Get owner by username from Supabase"""
    try:
        response = supabase.table('owners').select('*').eq('username', username).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Error fetching owner: {e}")
        return None

def get_all_vegetables():
    """Get all vegetables from Supabase"""
    try:
        response = supabase.table('vegetables').select('*').order('name').execute()
        return response.data
    except Exception as e:
        print(f"Error fetching vegetables: {e}")
        return []

def get_user_bills(user_id):
    """Get bills for a specific user"""
    try:
        response = supabase.table('bills').select('*').eq('user_id', user_id).order('date', desc=True).execute()
        return response.data
    except Exception as e:
        print(f"Error fetching bills: {e}")
        return []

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
            print(f"File saved successfully: {file_path}")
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
        
        user = get_user_by_username(uname)
        if user and check_password_hash(user['password'], pwd):
            session.clear()
            session['user_id'] = user['id']
            flash(f'Welcome back, {user["fullname"]}!')
            return redirect(url_for('customer_dashboard'))
        else:
            flash('Invalid credentials! Please try again.')
    return render_template('login.html')

@app.route('/owner_login', methods=['POST'])
def owner_login():
    uname = request.form['username']
    pwd = request.form['password']
    
    owner = get_owner_by_username(uname)
    if owner and check_password_hash(owner['password'], pwd):
        session.clear()
        session['owner_id'] = owner['id']
        flash(f'Welcome, {owner["username"]}!')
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
        
        # Check if username exists
        if get_user_by_username(username):
            flash('Username already exists!')
            return redirect(url_for('register'))
        
        # Check if phone exists
        try:
            phone_check = supabase.table('users').select('*').eq('phone', phone).execute()
            if phone_check.data:
                flash('Phone number already registered!')
                return redirect(url_for('register'))
        except Exception as e:
            flash('Error checking phone number!')
            return redirect(url_for('register'))
        
        hashed_pw = generate_password_hash(password)
        
        try:
            response = supabase.table('users').insert({
                'fullname': fullname,
                'phone': phone,
                'address': address,
                'username': username,
                'password': hashed_pw
            }).execute()
            
            if response.data:
                flash('Account created successfully! Please log in.')
                return redirect(url_for('login'))
            else:
                flash('Error creating account. Please try again.')
                return redirect(url_for('register'))
        except Exception as e:
            flash('Error creating account. Please try again.')
            print(f"Registration error: {e}")
            return redirect(url_for('register'))
    
    return render_template('register.html')

@app.route('/forgot', methods=['GET', 'POST'])
def forgot():
    if request.method == 'POST':
        username = request.form['username']
        user = get_user_by_username(username)
        if not user:
            flash('Username not found!')
            return redirect(url_for('forgot'))
        flash(f'Password reset request for {username}. Contact shop owner.')
        return redirect(url_for('login'))
    return render_template('forgot.html')

@app.route('/logout')
def logout():
    username = None
    if 'user_for bill in billsid' in session:
        try:
            response = supabase.table('users').select('fullname').eq('id', session['user_id']).execute()
            username = response.data[0]['fullname'] if response.data else None
        except:
            pass
    elif 'owner_id' in session:
        try:
            response = supabase.table('owners').select('username').eq('id', session['owner_id']).execute()
            username = response.data[0]['username'] if response.data else None
        except:
            pass
    
    session.clear()
    flash(f'Goodbye{", " + username if username else ""}! You have been logged out.')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required('customer')
def customer_dashboard():
    try:
        # Get user info
        user_response = supabase.table('users').select('*').eq('id', session['user_id']).execute()
        user = user_response.data[0] if user_response.data else None
        
        if not user:
            flash('User not found!')
            return redirect(url_for('login'))
        
        # Get user bills
        bills = get_user_bills(user['id'])
        display_bills = []
        total_amount = 0

        # ✅ Loop through each bill
        for bill in bills:
            try:
                items_list = json.loads(bill['items']) if isinstance(bill['items'], str) else bill['items']
            except Exception:
                items_list = []
            
            display_bills.append({
                'id': bill['id'],
                'date': bill['date'],
                'total': bill['total'],
                'items': items_list,
                'bill_file': bill.get('bill_file')
            })
            total_amount += bill['total']
        
        # Get all vegetables for dropdown/selection
        vegetables = get_all_vegetables()
        
        return render_template(
            'customer_dashboard.html', 
            user=user, 
            vegetables=vegetables, 
            bills=display_bills, 
            total_amount=total_amount
        )
    
    except Exception as e:
        print(f"Dashboard error: {e}")
        flash('Error loading dashboard!')
        return redirect(url_for('login'))


@app.route('/owner_dashboard')
@login_required('owner')
def owner_dashboard():
    try:
        # Get all customers
        customers_response = supabase.table('users').select('*').order('fullname').execute()
        customers = customers_response.data
        
        # Get all vegetables
        vegetables = get_all_vegetables()
        
        # Get statistics
        total_customers = len(customers)
        
        bills_response = supabase.table('bills').select('*').execute()
        bills = bills_response.data
        total_bills = len(bills)
        total_revenue = sum(bill['total'] for bill in bills)
        
        return render_template('owner_dashboard.html', 
                             customers=customers, 
                             vegetables=vegetables,
                             total_customers=total_customers, 
                             total_bills=total_bills, 
                             total_revenue=total_revenue)
    
    except Exception as e:
        print(f"Owner dashboard error: {e}")
        flash('Error loading dashboard!')
        return redirect(url_for('login'))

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
    
    try:
        # Check if vegetable exists
        existing_veg = supabase.table('vegetables').select('*').eq('name', name).execute()
        
        if existing_veg.data:
            # Update existing vegetable
            old_price = existing_veg.data[0]['price']
            supabase.table('vegetables').update({
                'price': price,
                'updated_at': datetime.utcnow().isoformat()
            }).eq('name', name).execute()
            flash(f'Updated {name} price from ₹{old_price} to ₹{price}')
        else:
            # Add new vegetable
            supabase.table('vegetables').insert({
                'name': name,
                'price': price
            }).execute()
            flash(f'Added new vegetable: {name} at ₹{price}/kg')
    
    except Exception as e:
        print(f"Vegetable update error: {e}")
        flash('Error updating vegetable. Please try again.')
    
    return redirect(url_for('owner_dashboard'))

@app.route('/delete_vegetable/<int:veg_id>')
@login_required('owner')
def delete_vegetable(veg_id):
    try:
        veg_response = supabase.table('vegetables').select('name').eq('id', veg_id).execute()
        if not veg_response.data:
            flash('Vegetable not found!')
            return redirect(url_for('owner_dashboard'))
        
        veg_name = veg_response.data[0]['name']
        supabase.table('vegetables').delete().eq('id', veg_id).execute()
        flash(f'Deleted vegetable: {veg_name}')
    
    except Exception as e:
        print(f"Delete vegetable error: {e}")
        flash('Error deleting vegetable.')
    
    return redirect(url_for('owner_dashboard'))

@app.route('/owner_bill/<int:customer_id>', methods=['GET', 'POST'])
@login_required('owner')
def upload_bill(customer_id):
    try:
        customer_response = supabase.table('users').select('*').eq('id', customer_id).execute()
        if not customer_response.data:
            flash('Customer not found!')
            return redirect(url_for('owner_dashboard'))
        
        customer = customer_response.data[0]
        vegetables = get_all_vegetables()
        
        if request.method == 'POST':
            print("Processing bill upload...")
            
            items = []
            total = 0
            
            for veg in vegetables:
                qty_str = request.form.get(f'veg_{veg["id"]}', '0')
                try:
                    qty = float(qty_str or 0)
                    if qty > 0:
                        item_total = veg['price'] * qty
                        total += item_total
                        items.append({
                            'name': veg['name'], 
                            'price': veg['price'], 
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
            
            # Save bill to Supabase
            bill_data = {
                'user_id': customer['id'],
                'items': json.dumps(items),
                'total': round(total, 2),
                'bill_file': bill_file
            }
            
            response = supabase.table('bills').insert(bill_data).execute()
            
            if response.data:
                flash(f'Bill uploaded successfully for {customer["fullname"]}! Total: ₹{total:.2f}')
                return redirect(url_for('owner_dashboard'))
            else:
                flash('Error saving bill! Please try again.')
        
        return render_template('upload_bill.html', customer=customer, vegetables=vegetables)
    
    except Exception as e:
        print(f"Upload bill error: {e}")
        flash('Error processing bill!')
        return redirect(url_for('owner_dashboard'))

@app.route('/view_customer_bills/<int:customer_id>')
@login_required('owner')
def view_customer_bills(customer_id):
    try:
        customer_response = supabase.table('users').select('*').eq('id', customer_id).execute()
        if not customer_response.data:
            flash('Customer not found!')
            return redirect(url_for('owner_dashboard'))
        
        customer = customer_response.data[0]
        bills = get_user_bills(customer_id)
        
        display_bills = []
        total_amount = 0
        
        # Fix date format issues
        bills = fix_bill_dates(bills)
        
         # Fix date format issues
        bills = fix_bill_dates(bills)
        
        for bill in bills:
            try:
                items_list = json.loads(bill['items']) if isinstance(bill['items'], str) else bill['items']
            except:
                items_list = []
            
            display_bills.append({
                'id': bill['id'],
                'date': bill['date'],
                'total': bill['total'],
                'items': items_list,
                'items_list': items_list,  # Add this for template compatibility
                'bill_file': bill['bill_file']
            })
            total_amount += bill['total']
        
        return render_template('customer_bills.html', 
                             customer=customer, 
                             bills=display_bills, 
                             total_amount=total_amount)
    
    except Exception as e:
        print(f"View customer bills error: {e}")
        flash('Error loading bills!')
        return redirect(url_for('owner_dashboard'))

@app.route('/delete_bill/<int:bill_id>')
@login_required('owner')
def delete_bill(bill_id):
    try:
        bill_response = supabase.table('bills').select('*').eq('id', bill_id).execute()
        if not bill_response.data:
            flash('Bill not found!')
            return redirect(url_for('owner_dashboard'))
        
        bill = bill_response.data[0]
        customer_id = bill['user_id']
        
        # Delete file if exists
        if bill['bill_file']:
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], bill['bill_file'])
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    print(f"Deleted file: {file_path}")
                except Exception as e:
                    print(f"Error deleting file: {e}")
        
        # Delete bill from Supabase
        supabase.table('bills').delete().eq('id', bill_id).execute()
        flash('Bill deleted successfully!')
        
        return redirect(url_for('view_customer_bills', customer_id=customer_id))
    
    except Exception as e:
        print(f"Delete bill error: {e}")
        flash('Error deleting bill!')
        return redirect(url_for('owner_dashboard'))

@app.route('/delete_customer/<int:user_id>', methods=['POST'])
@login_required('owner')
def delete_customer(user_id):
    try:
        user_response = supabase.table('users').select('fullname').eq('id', user_id).execute()
        if not user_response.data:
            flash("Customer not found!", "error")
            return redirect(url_for('owner_dashboard'))
        
        user_name = user_response.data[0]['fullname']
        supabase.table('users').delete().eq('id', user_id).execute()
        flash(f"Customer '{user_name}' deleted successfully!", "success")
    
    except Exception as e:
        print(f"Delete customer error: {e}")
        flash("Error deleting customer!", "error")
    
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

# ---------------- API ROUTES FOR SUPABASE INTEGRATION ---------------- #
@app.route('/api/vegetables', methods=['GET', 'POST'])
def api_vegetables():
    if request.method == 'POST':
        try:
            data = request.json
            response = supabase.table('vegetables').insert(data).execute()
            return jsonify({'success': True, 'data': response.data})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)})
    else:
        try:
            vegetables = get_all_vegetables()
            return jsonify({'success': True, 'data': vegetables})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)})

@app.route('/api/users', methods=['GET'])
def api_users():
    try:
        response = supabase.table('users').select('id,fullname,phone,address,username,created_at').execute()
        return jsonify({'success': True, 'data': response.data})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.errorhandler(404)
def not_found(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    return render_template('500.html'), 500
def fix_bill_dates(bills):
    """Convert date strings to datetime objects"""
    for bill in bills:
        if isinstance(bill.get('date'), str):
            try:
                # Try different date formats from Supabase
                date_str = bill['date']
                if 'T' in date_str:
                    # ISO format with T separator
                    bill['date'] = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                else:
                    # Other formats
                    bill['date'] = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S')
            except:
                # If all parsing fails, use current time
                bill['date'] = datetime.now()
    return bills
def init_supabase_data():
    """Initialize Supabase with default data"""
    try:
        print("🔄 Checking Supabase tables and initializing data...")
        
        # First, check if tables exist by trying to select from them
        try:
            supabase.table('owners').select('id').limit(1).execute()
            print("✅ Owners table exists")
        except Exception as e:
            print(f"❌ Owners table issue: {e}")
            print("Please run the SQL commands in your Supabase SQL Editor first!")
            return
        
        try:
            supabase.table('vegetables').select('id').limit(1).execute()
            print("✅ Vegetables table exists")
        except Exception as e:
            print(f"❌ Vegetables table issue: {e}")
            return
        
        # Create default owners
        owners_to_create = [
            {'username': 'owner', 'password': generate_password_hash('owner123')},
            {'username': 'Akana MuraliKrishna', 'password': generate_password_hash('9948584848')}
        ]
        
        for owner_data in owners_to_create:
            try:
                existing_owner = supabase.table('owners').select('*').eq('username', owner_data['username']).execute()
                if not existing_owner.data:
                    result = supabase.table('owners').insert(owner_data).execute()
                    print(f"✅ Created owner: {owner_data['username']}")
                else:
                    print(f"ℹ️ Owner already exists: {owner_data['username']}")
            except Exception as e:
                print(f"❌ Error creating owner {owner_data['username']}: {e}")
        
        # Create default vegetables
        vegetables_to_create = [
            {'name': 'Tomato', 'price': 30},
            {'name': 'Onion', 'price': 25},
            {'name': 'Potato', 'price': 20},
            {'name': 'Carrot', 'price': 35},
            {'name': 'Cabbage', 'price': 15}
        ]
        
        for veg_data in vegetables_to_create:
            try:
                existing_veg = supabase.table('vegetables').select('*').eq('name', veg_data['name']).execute()
                if not existing_veg.data:
                    result = supabase.table('vegetables').insert(veg_data).execute()
                    print(f"✅ Created vegetable: {veg_data['name']}")
                else:
                    print(f"ℹ️ Vegetable already exists: {veg_data['name']}")
            except Exception as e:
                print(f"❌ Error creating vegetable {veg_data['name']}: {e}")
        
        print("✅ Supabase data initialization completed!")
    
    except Exception as e:
        print(f"❌ Error initializing Supabase data: {e}")
        print("💡 Make sure you've created the tables in Supabase SQL Editor first!")

if __name__ == '__main__':
    create_tables()
    init_supabase_data()
    
    # Railway configuration
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
    create_tables()
    init_supabase_data()
    
    # For production deployment
    port = int(os.environ.get('PORT', 5000))
    debug_mode = os.environ.get('FLASK_ENV') != 'production'
    
    print("🚀 Starting Sree Venkateswara Vegetables application with Supabase")
    print("🌐 Visit: http://localhost:5000" if debug_mode else "🌐 Production mode")
    print("👤 Owner login: owner/owner123 or Akana MuraliKrishna/9948584848")
    
    app.run(host='0.0.0.0', port=port, debug=debug_mode)