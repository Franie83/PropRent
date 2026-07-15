from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, jsonify, session
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, login_user, logout_user,
    login_required, current_user, UserMixin
)
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta, date
import os
import time
import json
import base64
from functools import wraps
from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, DateField, SubmitField
from wtforms.validators import DataRequired, Email
from sqlalchemy import func
from flask_wtf.file import FileField, FileAllowed, FileRequired
from werkzeug.utils import secure_filename
from sqlalchemy import func  # Already there probably


app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev-secret-key-change-in-production'
app.config['WTF_CSRF_ENABLED'] = True

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, 'instance', 'proprent.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DATABASE_PATH}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

os.makedirs('instance', exist_ok=True)
os.makedirs('templates/auth', exist_ok=True)
os.makedirs('templates/dashboards', exist_ok=True)
os.makedirs('templates/forms', exist_ok=True)
os.makedirs('static/uploads/profiles', exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


# WTForms for Edit User

class EditUserForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired()])
    phone = StringField('Phone')
    nin = StringField('NIN')
    dob = DateField('Date of Birth', format='%Y-%m-%d')

    role = SelectField(
        'Role',
        choices=[
            
            ('Renter', 'Renter'),
            ('Rentee', 'Rentee')
            
        ],
        validators=[DataRequired()]
    )

    subscription_expiry = DateField(
        'Subscription Expiry',
        format='%Y-%m-%d'
    )

    # ✅ IMPORTANT FIX
    # Prevents old filename from being treated as an uploaded file
    profile_image = FileField(
        'Profile Image',
        render_kw={'value': ''}   # ← THIS is the key line
    )

    submit = SubmitField('Update User')



# User model
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128))
    name = db.Column(db.String(100))
    phone = db.Column(db.String(20))
    nin = db.Column(db.String(11), unique=True)
    dob = db.Column(db.Date)
    profile_image = db.Column(db.String(200))
    role = db.Column(db.String(20))
    subscription_expiry = db.Column(db.Date)
    last_payment_date = db.Column(db.Date)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def subscription_status(self):
        if not self.subscription_expiry:
            return 'Expired'
        return 'Expired' if self.subscription_expiry < date.today() else 'Active'

    def is_subscribed(self):
        return self.subscription_status == 'Active'


class Property(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    
    # A. Property Details
    property_type = db.Column(db.String(20))  # Flat, Self-contain, etc.
    description = db.Column(db.Text)
    bedrooms = db.Column(db.Integer)
    sitting_rooms = db.Column(db.Integer)
    toilets = db.Column(db.Integer)
    total_rooms = db.Column(db.Integer)
    floor_level = db.Column(db.String(10))  # 1st, 2nd, etc.
    
    # B. Location Details
    house_number = db.Column(db.String(10))
    street = db.Column(db.String(100))
    community = db.Column(db.String(100))
    local_government = db.Column(db.String(100))
    state = db.Column(db.String(50))
    
    # C. Pricing
    amount = db.Column(db.Float(precision=2))  # NUMBER(12,2)
    rent_duration = db.Column(db.String(10))  # Year, Month
    
    # D. Features (Y/N)
    parking_space = db.Column(db.String(1), default='N')
    running_water = db.Column(db.String(1), default='N')
    electricity_supply = db.Column(db.String(1), default='N')
    water_heater = db.Column(db.String(1), default='N')
    air_conditioning = db.Column(db.String(1), default='N')
    kitchen_cabinet = db.Column(db.String(1), default='N')
    wardrobe = db.Column(db.String(1), default='N')
    balcony = db.Column(db.String(1), default='N')
    fenced_compound = db.Column(db.String(1), default='N')
    security_guard = db.Column(db.String(1), default='N')
    generator = db.Column(db.String(1), default='N')
    solar_power = db.Column(db.String(1), default='N')
    internet_ready = db.Column(db.String(1), default='N')
    
    # E. Condition & Furnishing
    apartment_condition = db.Column(db.String(20))
    furnishing_status = db.Column(db.String(20))
    
    # F. Rules
    pets_allowed = db.Column(db.String(1), default='N')
    smoking_allowed = db.Column(db.String(1), default='N')
    
    # EXISTING FIELDS (keep these)
    title = db.Column(db.String(200), nullable=False)
    location = db.Column(db.String(200), nullable=False)
    price = db.Column(db.Float, nullable=False)
    video = db.Column(db.Text)
    video_duration = db.Column(db.Integer, default=90)
    renter_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    renter = db.relationship('User', backref='properties')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# Transaction model
class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    user = db.relationship('User', backref='transactions')
    amount = db.Column(db.Float, nullable=False)
    payment_date = db.Column(db.Date, default=date.today)
    plan_days = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# Decorators
def subscription_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_subscribed():
            flash('⚠️ Active subscription required!', 'warning')
            return redirect(url_for('subscribe'))
        return f(*args, **kwargs)
    return decorated_function


# Helper
def user_to_dict(user):
    days_left = None
    if user.subscription_expiry:
        delta = (user.subscription_expiry - date.today()).days
        days_left = max(0, delta) if delta > 0 else "Expired"

    return {
        'id': user.id,
        'name': user.name or '',
        'email': user.email or '',
        'phone': user.phone or '',
        'role': user.role or 'User',
        'subscription_expiry': (
            user.subscription_expiry.isoformat()
            if user.subscription_expiry else None
        ),
        'subscription_status': user.subscription_status,
        'last_payment_date': (
            user.last_payment_date.strftime('%m/%d/%Y')
            if user.last_payment_date else None
        ),
        'days_left': days_left
    }


# Seed test users
def create_test_users():
    with app.app_context():
        db.create_all()
<<<<<<< HEAD
        
        # Check if users already exist
        if User.query.count() > 0:
            print("✅ Database already has users. Skipping seed.")
            return
        
        # Create users with proper data
        users = [
            {
                'email': 'admin@proprent.com',
                'name': 'System Admin',
                'role': 'Admin',
                'phone': '+2348012345678',
                'password': 'admin123',
                'subscription_expiry': date(2027, 12, 31)
            },
            {
                'email': 'landlord1@proprent.com',
                'name': 'John Smith',
                'role': 'Renter',  # Using Renter as landlord
                'phone': '+2348012345679',
                'password': 'password123',
                'subscription_expiry': date(2026, 12, 15)
            },
            {
                'email': 'landlord2@proprent.com',
                'name': 'Sarah Johnson',
                'role': 'Renter',
                'phone': '+2348012345680',
                'password': 'password123',
                'subscription_expiry': date(2026, 11, 20)
            },
            {
                'email': 'landlord3@proprent.com',
                'name': 'Michael Chen',
                'role': 'Renter',
                'phone': '+2348012345681',
                'password': 'password123',
                'subscription_expiry': date(2026, 10, 10)
            },
            {
                'email': 'renter1@proprent.com',
                'name': 'Emily Davis',
                'role': 'Rentee',
                'phone': '+2348012345682',
                'password': 'password123',
                'subscription_expiry': date(2026, 9, 5)
            },
            {
                'email': 'renter2@proprent.com',
                'name': 'David Wilson',
                'role': 'Rentee',
                'phone': '+2348012345683',
                'password': 'password123',
                'subscription_expiry': date(2026, 8, 25)
            }
        ]
        
        for user_data in users:
            user = User(
                email=user_data['email'],
                name=user_data['name'],
                role=user_data['role'],
                phone=user_data['phone'],
                subscription_expiry=user_data['subscription_expiry']
            )
            user.set_password(user_data['password'])
            db.session.add(user)
        
        db.session.commit()
        print("✅ CREATED 6 USERS WITH PHONE NUMBERS & EXPIRY DATES")
        
        # Create sample properties
        properties = [
            {
                'title': 'Modern Downtown Apartment',
                'location': '123 Main St, New York, NY 10001',
                'price': 2500.00,
                'property_type': 'Apartment',
                'description': 'Spacious 2-bedroom apartment in the heart of downtown.',
                'bedrooms': 2,
                'sitting_rooms': 1,
                'toilets': 2,
                'total_rooms': 4,
                'floor_level': '3rd',
                'house_number': '123',
                'street': 'Main St',
                'community': 'Downtown',
                'local_government': 'Manhattan',
                'state': 'NY',
                'amount': 2500.00,
                'rent_duration': 'Month',
                'apartment_condition': 'Excellent',
                'furnishing_status': 'Fully Furnished',
                'renter_email': 'landlord1@proprent.com'
            },
            {
                'title': 'Cozy Studio in Brooklyn',
                'location': '456 Bedford Ave, Brooklyn, NY 11211',
                'price': 1800.00,
                'property_type': 'Studio',
                'description': 'Charming studio with exposed brick walls.',
                'bedrooms': 1,
                'sitting_rooms': 1,
                'toilets': 1,
                'total_rooms': 2,
                'floor_level': '2nd',
                'house_number': '456',
                'street': 'Bedford Ave',
                'community': 'Williamsburg',
                'local_government': 'Brooklyn',
                'state': 'NY',
                'amount': 1800.00,
                'rent_duration': 'Month',
                'apartment_condition': 'Good',
                'furnishing_status': 'Semi-Furnished',
                'renter_email': 'landlord1@proprent.com'
            },
            {
                'title': 'Luxury Beachfront Villa',
                'location': '789 Ocean Dr, Malibu, CA 90265',
                'price': 5500.00,
                'property_type': 'Villa',
                'description': 'Stunning 4-bedroom villa with ocean views.',
                'bedrooms': 4,
                'sitting_rooms': 2,
                'toilets': 3,
                'total_rooms': 7,
                'floor_level': 'Ground',
                'house_number': '789',
                'street': 'Ocean Dr',
                'community': 'Malibu Beach',
                'local_government': 'Los Angeles',
                'state': 'CA',
                'amount': 5500.00,
                'rent_duration': 'Month',
                'apartment_condition': 'Excellent',
                'furnishing_status': 'Luxury Furnished',
                'renter_email': 'landlord2@proprent.com'
            },
            {
                'title': 'Suburban Family Home',
                'location': '321 Oak St, Austin, TX 78701',
                'price': 3200.00,
                'property_type': 'House',
                'description': 'Beautiful 3-bedroom house with a large backyard.',
                'bedrooms': 3,
                'sitting_rooms': 2,
                'toilets': 2,
                'total_rooms': 6,
                'floor_level': 'Ground',
                'house_number': '321',
                'street': 'Oak St',
                'community': 'Suburban Hills',
                'local_government': 'Austin',
                'state': 'TX',
                'amount': 3200.00,
                'rent_duration': 'Month',
                'apartment_condition': 'Good',
                'furnishing_status': 'Fully Furnished',
                'renter_email': 'landlord2@proprent.com'
            },
            {
                'title': 'City Center Loft',
                'location': '555 Market St, San Francisco, CA 94105',
                'price': 2800.00,
                'property_type': 'Loft',
                'description': 'Industrial-style loft with high ceilings.',
                'bedrooms': 2,
                'sitting_rooms': 1,
                'toilets': 1,
                'total_rooms': 4,
                'floor_level': '5th',
                'house_number': '555',
                'street': 'Market St',
                'community': 'Financial District',
                'local_government': 'San Francisco',
                'state': 'CA',
                'amount': 2800.00,
                'rent_duration': 'Month',
                'apartment_condition': 'Excellent',
                'furnishing_status': 'Fully Furnished',
                'renter_email': 'landlord3@proprent.com'
            },
            {
                'title': 'Garden Cottage',
                'location': '777 Rose Ln, Portland, OR 97201',
                'price': 1600.00,
                'property_type': 'Cottage',
                'description': 'Quaint 1-bedroom cottage with a beautiful garden.',
                'bedrooms': 1,
                'sitting_rooms': 1,
                'toilets': 1,
                'total_rooms': 3,
                'floor_level': 'Ground',
                'house_number': '777',
                'street': 'Rose Ln',
                'community': 'Rose Garden',
                'local_government': 'Portland',
                'state': 'OR',
                'amount': 1600.00,
                'rent_duration': 'Month',
                'apartment_condition': 'Good',
                'furnishing_status': 'Semi-Furnished',
                'renter_email': 'landlord3@proprent.com'
            }
        ]
        
        for prop_data in properties:
            renter = User.query.filter_by(email=prop_data['renter_email']).first()
            if renter:
                property_obj = Property(
                    title=prop_data['title'],
                    location=prop_data['location'],
                    price=prop_data['price'],
                    property_type=prop_data['property_type'],
                    description=prop_data['description'],
                    bedrooms=prop_data['bedrooms'],
                    sitting_rooms=prop_data['sitting_rooms'],
                    toilets=prop_data['toilets'],
                    total_rooms=prop_data['total_rooms'],
                    floor_level=prop_data['floor_level'],
                    house_number=prop_data['house_number'],
                    street=prop_data['street'],
                    community=prop_data['community'],
                    local_government=prop_data['local_government'],
                    state=prop_data['state'],
                    amount=prop_data['amount'],
                    rent_duration=prop_data['rent_duration'],
                    apartment_condition=prop_data['apartment_condition'],
                    furnishing_status=prop_data['furnishing_status'],
                    renter_id=renter.id,
                    is_active=True
                )
                db.session.add(property_obj)
        
        db.session.commit()
        print(f"✅ Created {len(properties)} sample properties")
=======
        User.query.delete()

        admin = User(
            email='admin@proprent.com',
            name='System Admin',
            role='Admin',
            phone='08012345678'
        )
        admin.set_password('admin')
        db.session.add(admin)

        renter_user = User(
            email='renter@test.com',
            name='Test Renter',
            role='Renter',
            phone='08098765432',
            subscription_expiry=date(2025, 12, 15)
        )
        renter_user.set_password('renter123')
        db.session.add(renter_user)

        rentee_user = User(
            email='rentee@test.com',
            name='Test Rentee',
            role='Rentee',
            phone='08123456789',
            subscription_expiry=date(2026, 1, 15)
        )
        rentee_user.set_password('rentee123')
        db.session.add(rentee_user)

        agent_user = User(
            email='agent@test.com',
            name='Test Agent',
            role='Agent',
            phone='07012345678',
            subscription_expiry=date(2025, 12, 13)
        )
        agent_user.set_password('agent123')
        db.session.add(agent_user)

        db.session.commit()
        print("✅ CREATED 4 USERS WITH PHONE NUMBERS & CORRECT EXPIRY DATES")
>>>>>>> 0c00745035a7153ba7fa0f41cf2d47ac7d9245b0


# Routes
@app.route('/')
def index():
    return redirect(url_for('login'))


@app.route('/init-db')
def init_db():
    create_test_users()
<<<<<<< HEAD
    flash('✅ Database reset with 6 test users and sample properties!')
    return redirect(url_for('login'))


@app.route('/quick-login')
def quick_login():
    """Quick access demo login page"""
    return render_template('auth/quick_login.html')


=======
    flash('✅ Database reset with 4 test users!')
    return redirect(url_for('login'))


>>>>>>> 0c00745035a7153ba7fa0f41cf2d47ac7d9245b0
@app.route('/login', methods=['GET', 'POST'])
def login():
    print("🔍 LOGIN DEBUG START")  # ← ADD THESE
    
    if request.method == 'GET':
        session.pop('_flashes', None)
        print("📱 GET request - showing login page")

    if request.method == 'POST':
<<<<<<< HEAD
        email = request.form.get('email', '').lower().strip()
        password = request.form.get('password', '')
=======
        email = request.form['email'].lower().strip()
        password = request.form['password']
>>>>>>> 0c00745035a7153ba7fa0f41cf2d47ac7d9245b0
        print(f"📧 Email: '{email}'")
        print(f"🔑 Password: '{password[:3]}***'")  # Hide full password
        
        user = User.query.filter_by(email=email).first()
        if user:
            print(f"👤 User FOUND: {user.id} - {user.email} - Role: {user.role}")
            print(f"✅ Password check: {user.check_password(password)}")
        else:
            print("❌ NO USER FOUND")
            
        if user and user.check_password(password):
            print("🎉 LOGIN SUCCESS!")
            login_user(user)
            session.pop('_flashes', None)
<<<<<<< HEAD
            
            # Redirect based on role
            if user.role == 'Admin':
                print("👑 Redirecting to admin_dashboard")
                return redirect(url_for('admin_dashboard'))
            elif user.role == 'Renter':
                print("🏠 Redirecting to dashboard")
                return redirect(url_for('dashboard'))
            elif user.role == 'Rentee':
                print("🏠 Redirecting to browse properties")
                return redirect(url_for('browse_properties'))
            else:
                print("🏠 Redirecting to dashboard")
                return redirect(url_for('dashboard'))
        else:
            print("❌ LOGIN FAILED")
            flash('❌ Invalid credentials', 'error')
=======
            if user.role == 'Admin':
                print("👑 Redirecting to admin_dashboard")
                return redirect(url_for('admin_dashboard'))
            print("🏠 Redirecting to dashboard")
            return redirect(url_for('dashboard'))
        else:
            print("❌ LOGIN FAILED")
        flash('❌ Invalid credentials', 'error')
>>>>>>> 0c00745035a7153ba7fa0f41cf2d47ac7d9245b0
    
    print("📱 Returning login template")
    return render_template('auth/login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    print("🔍 SIGNUP DEBUG START")
    
    if request.method == 'POST':
        print("📝 POST data received:")
        for key, value in request.form.items():
            print(f"  {key}: '{value[:50]}...'")
        
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').lower().strip()
        nin = request.form.get('nin', '').strip()
        raw_phone = request.form.get('phone', '').strip()  # Raw 10-digit input
        full_phone = request.form.get('full_phone', '').strip()  # Formatted +234...
        dob_str = request.form.get('dob')
        password = request.form.get('password')
        profile_image_b64 = request.form.get('profile_image', '')
        role = request.form.get('role', 'Renter')  # 🔥 NEW: Role from form
        
        print(f"📊 Parsed: name='{name}', email='{email}', nin='{nin}' (len={len(nin)}), raw_phone='{raw_phone}', full_phone='{full_phone}', role='{role}', has_photo={bool(profile_image_b64)}")
        
        # ✅ NIGERIA PHONE VALIDATION (NEW!)
        if full_phone and full_phone.startswith('+234') and len(full_phone) == 14:
            phone = full_phone  # ✅ Use formatted phone
            print(f"✅ Phone validated: {phone}")
        elif raw_phone and len(raw_phone) == 10 and raw_phone[:2] in ['70', '80', '90', '91', '81']:
            phone = '+234' + raw_phone  # Auto-format
            print(f"✅ Phone auto-formatted: {phone}")
        else:
            print(f"❌ INVALID PHONE: raw='{raw_phone}', full='{full_phone}'")
            flash('❌ Phone must be 10 digits starting with 70/80/90/91/81', 'error')
            return render_template('auth/signup.html')
        
        # Validation with DEBUG
        missing = []
        if not name: missing.append('name')
        if not email: missing.append('email')
        if not nin: missing.append('nin')
        if not dob_str: missing.append('dob')
        if not password: missing.append('password')
        if not profile_image_b64: missing.append('photo')
        if not role or role not in ['Renter', 'Rentee', 'Agent']: missing.append('role')
        
        if missing:
            print(f"❌ MISSING FIELDS: {missing}")
            flash(f'All fields required: {", ".join(missing)}', 'error')
            return render_template('auth/signup.html')
        
        if len(nin) != 11 or not nin.isdigit():
            print(f"❌ NIN INVALID: '{nin}' (len={len(nin)})")
            flash('NIN must be exactly 11 digits', 'error')
            return render_template('auth/signup.html')
        
        if User.query.filter((User.email == email) | (User.nin == nin)).first():
            print(f"❌ DUPLICATE: email='{email}' or nin='{nin}'")
            flash('Email or NIN already registered', 'error')
            return render_template('auth/signup.html')
        
        # Validate role
        if role not in ['Renter', 'Rentee', 'Agent']:
            print(f"❌ INVALID ROLE: '{role}'")
            flash('Invalid role selected', 'error')
            return render_template('auth/signup.html')
        
        print("✅ ALL VALIDATIONS PASSED - Creating user...")
        
        # Save photo
        filename = None
        try:
            image_data = base64.b64decode(profile_image_b64.split(',')[1])
            filename = f"profile_{nin}_{int(time.time())}.jpg"
            filepath = os.path.join('static/uploads/profiles', filename)
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, 'wb') as f:
                f.write(image_data)
            print(f"✅ Photo saved: {filename}")
        except Exception as e:
            print(f"❌ Photo error: {e}")
            flash('Photo save failed', 'error')
            return render_template('auth/signup.html')
        
        # Create user with FORMATTED PHONE ✅
        dob = datetime.strptime(dob_str, '%Y-%m-%d').date()
        user = User(
            name=name, 
            email=email, 
            phone=phone,  # ✅ SAVES +2348098765432
            nin=nin, 
            dob=dob, 
            profile_image=filename, 
            role=role
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        print(f"🎉 USER CREATED: ID={user.id}, email={email}, phone={phone}, role={role}")
        
        flash(f'✅ Account created as {role}! Please sign in.', 'success')
        return redirect(url_for('login'))
    
    print("📱 Showing signup form")
    return render_template('auth/signup.html')


@app.route('/admin/dashboard')
@app.route('/admin')
@login_required
def admin_dashboard():
    if current_user.role != 'Admin':
        flash('Access denied! Admins only.', 'error')
        return redirect(url_for('dashboard'))

    # Get tab and all searches
    active_tab = request.args.get('tab', 'users')
    search_query = request.args.get('search', '').lower().strip()
    trans_search = request.args.get('trans_search', '').lower().strip()
    prop_search = request.args.get('prop_search', '').lower().strip()
    
    today = date.today()
    total_users = User.query.count()
    total_properties = Property.query.count()
    total_revenue = db.session.query(func.sum(Transaction.amount)).scalar() or 0
    total_transactions = Transaction.query.count()

    # ✅ USERS - Fixed
    if active_tab == 'users':
        if search_query:
            users = User.query.filter(
                db.or_(
                    User.name.ilike(f'%{search_query}%'),
                    User.email.ilike(f'%{search_query}%')
                )
            ).order_by(User.name.asc()).all()
        else:
            users = User.query.order_by(User.name.asc()).all()
    else:
        users = User.query.order_by(User.name.asc()).all()  # Always load users

    # ✅ PROPERTIES - FIXED! Always load for properties tab
    if active_tab == 'properties':
        if prop_search:
            properties = Property.query.filter(
                db.or_(
                    Property.title.ilike(f'%{prop_search}%'),
<<<<<<< HEAD
                    Property.location.ilike(f'%{prop_search}%'),
                    Property.community.ilike(f'%{prop_search}%')
=======
                    Property.address.ilike(f'%{prop_search}%'),
                    Property.city.ilike(f'%{prop_search}%')
>>>>>>> 0c00745035a7153ba7fa0f41cf2d47ac7d9245b0
                )
            ).order_by(Property.created_at.desc()).all()
        else:
            properties = Property.query.order_by(Property.created_at.desc()).all()  # ✅ ALWAYS LOAD!
    else:
        properties = []  # Empty only for other tabs

    # ✅ TRANSACTIONS
    if active_tab == 'transactions':
        if trans_search:
            filtered_transactions = (
                Transaction.query.join(User)
                .filter(
                    db.or_(
                        User.name.ilike(f'%{trans_search}%'),
                        User.email.ilike(f'%{trans_search}%')
                    )
                )
                .order_by(Transaction.created_at.desc())
                .all()
            )
        else:
            filtered_transactions = (
                Transaction.query.join(User)
                .order_by(Transaction.created_at.desc())
                .limit(20)
                .all()
            )
    else:
        filtered_transactions = []

    recent_transactions = filtered_transactions if active_tab == 'transactions' else (
        Transaction.query.join(User).order_by(Transaction.created_at.desc()).limit(10).all()
    )

    return render_template(
        'dashboards/admin.html',
        users=users,
        properties=properties,  # ✅ Key fix
        today=today,
        total_users=total_users,
        total_revenue=total_revenue,
        total_transactions=total_transactions,
        total_properties=total_properties,
        recent_transactions=recent_transactions,
        filtered_transactions=filtered_transactions,
        active_tab=active_tab,
        search_query=search_query,
        trans_search=trans_search,
        prop_search=prop_search,
        filtered_count=len(properties) if active_tab == 'properties' else len(users)
    )
<<<<<<< HEAD

=======
>>>>>>> 0c00745035a7153ba7fa0f41cf2d47ac7d9245b0
@app.route('/property/<int:property_id>')
@login_required
def property_detail(property_id):
    property_obj = Property.query.filter_by(
        id=property_id, is_active=True
    ).first_or_404()

    # ---------------- VIDEO SECTION ----------------
    if property_obj.video:
        video_section = f'''
        <div class="w-full aspect-video bg-black rounded-2xl mb-8 overflow-hidden">
            <video src="{property_obj.video}" controls class="w-full h-full" autoplay muted>
                Your browser doesn't support video.
            </video>
        </div>
        '''
    else:
        video_section = '''
        <div class="w-full h-64 bg-gradient-to-br from-gray-200 to-gray-300 rounded-2xl mb-8 flex items-center justify-center">
            <span class="text-4xl text-gray-500">📷 No video available</span>
        </div>
        '''

    # ---------------- RENTER CONTACT ----------------
    if property_obj.renter and property_obj.renter.phone:
        renter_contact_section = f'''
        <div class="bg-gradient-to-r from-emerald-50 to-green-50 border-2 border-emerald-200 rounded-3xl p-6 mb-8">
            <div class="flex items-center justify-between mb-4">
                <div>
                    <p class="text-sm font-medium text-emerald-800 mb-1">📞 Renter Contact</p>
                    <p class="text-2xl font-bold text-gray-900">{property_obj.renter.name or 'Renter'}</p>
                </div>
                <div class="text-4xl">📱</div>
            </div>
            <a href="tel:{property_obj.renter.phone}"
               class="w-full block bg-gradient-to-r from-emerald-500 to-green-600 text-white py-4 px-8 rounded-2xl font-bold text-xl shadow-2xl hover:shadow-3xl hover:-translate-y-1 transition-all text-center flex items-center justify-center gap-3">
                📞 Call {property_obj.renter.name or 'Renter'}
                <span class="text-sm font-normal ml-2">({property_obj.renter.phone})</span>
            </a>
        </div>
        '''
    else:
        renter_contact_section = '''
        <div class="bg-yellow-50 border-2 border-yellow-200 rounded-2xl p-6 mb-8">
            <div class="text-center">
                <div class="text-5xl mb-4 text-yellow-500">📞</div>
                <p class="text-lg font-bold text-gray-800 mb-2">Renter Contact Unavailable</p>
                <p class="text-sm text-gray-600">Phone number not provided for this listing.</p>
            </div>
        </div>
        '''

    # ---------------- FEATURES ----------------
    feature_map = [
        ("parking_space", "🅿 Parking"),
        ("running_water", "🚰 Water"),
        ("electricity_supply", "⚡ Power"),
        ("generator", "🔌 Generator"),
        ("solar_power", "☀ Solar"),
        ("internet_ready", "🌐 Internet"),
        ("security_guard", "🛡 Security"),
        ("water_heater", "🔥 Water Heater"),
        ("air_conditioning", "❄ AC"),
        ("kitchen_cabinet", "🍽 Kitchen Cabinet"),
        ("wardrobe", "👗 Wardrobe"),
        ("balcony", "🏖 Balcony"),
        ("fenced_compound", "🏡 Fenced Compound"),
    ]
    features_html = ""
    for attr, label in feature_map:
        if getattr(property_obj, attr, "N") == "Y":
            features_html += f'<span class="badge">{label}</span> '

    # ---------------- RULES ----------------
    rules = []
    if property_obj.pets_allowed == "Y":
        rules.append("🐕 Pets Allowed")
    if property_obj.smoking_allowed == "Y":
        rules.append("🚭 Smoking Allowed")
    rules_html = " • ".join(rules) if rules else "No special rules"

    # ---------------- HTML ----------------
    html = f"""
    <div class="p-8 space-y-6">
        <!-- TITLE & LOCATION -->
        <div>
            <h2 class="text-3xl font-bold text-gray-900 mb-2">{property_obj.title}</h2>
            <p class="text-xl text-gray-600">📍 {property_obj.house_number} {property_obj.street}, {property_obj.community}, {property_obj.local_government}, {property_obj.state}</p>
        </div>

        <!-- VIDEO -->
        {video_section}

        <!-- PRICING -->
        <div class="text-3xl font-bold text-emerald-600 mb-3">💰 ₦{property_obj.price:,.0f} / {property_obj.rent_duration}</div>
        <div class="text-sm text-gray-500 mb-6">Total Amount: ₦{property_obj.amount:,.0f}</div>

        <!-- PROPERTY DETAILS -->
        <div class="text-lg text-gray-700 mb-4">
            🏠 Type: {property_obj.property_type} • Floor {property_obj.floor_level}<br>
            🚪 Rooms: {property_obj.total_rooms} | 🛏 Bedrooms: {property_obj.bedrooms} | 🛋 Sitting Rooms: {property_obj.sitting_rooms} | 🚿 Toilets: {property_obj.toilets}<br>
            📝 Description:<br> {property_obj.description or 'No description available.'}
        </div>

        <!-- FEATURES -->
        <div class="flex flex-wrap gap-2 mb-4">
            {features_html}
        </div>

        <!-- CONDITION & FURNISHING -->
        <div class="text-xs text-gray-600 mb-2">
            🏗 {property_obj.apartment_condition} • 🪑 {property_obj.furnishing_status}
        </div>

        <!-- RULES -->
        <div class="text-xs text-gray-600 mb-6">
            {rules_html}
        </div>

        <!-- RENTER CONTACT -->
        {renter_contact_section}

        <!-- FOOTER -->
        <div class="flex flex-wrap gap-4 pt-6 border-t border-gray-200">
            <span class="px-4 py-2 bg-green-100 text-green-800 rounded-full font-bold">✅ Active</span>
            <span class="px-4 py-2 bg-blue-100 text-blue-800 rounded-full font-bold">
                {'🎥 Live Video' if property_obj.video else '📷 Photos'}
            </span>
            <span class="px-3 py-2 bg-gray-100 text-gray-700 rounded-full text-sm">
                Posted {property_obj.created_at.strftime('%b %d, %Y')}
            </span>
        </div>
    </div>
    """

    return jsonify({'html': html})

<<<<<<< HEAD
# ✅ FIXED: EDIT PROPERTY ROUTE - Allows both Admin and Renters
@app.route('/edit-property/<int:property_id>', methods=['GET', 'POST'])
@login_required
def edit_property(property_id):
    # Check permissions based on role
    if current_user.role == 'Admin':
        # Admin can edit any property
        property_obj = Property.query.get_or_404(property_id)
    elif current_user.role == 'Renter':
        # Renter can only edit their own properties
        property_obj = Property.query.filter_by(
            id=property_id, 
            renter_id=current_user.id
        ).first()
        if not property_obj:
            flash('❌ Property not found or you don\'t have permission to edit it.', 'error')
            return redirect(url_for('dashboard'))
    else:
        flash('❌ You don\'t have permission to edit properties.', 'error')
        return redirect(url_for('dashboard'))

    # Handle POST (form submission)
    if request.method == 'POST':
        try:
            # Update all fields from form
            property_obj.title = request.form.get('title', property_obj.title)
            property_obj.location = request.form.get('location', property_obj.location)
            property_obj.price = float(request.form.get('price', property_obj.price or 0))
            property_obj.property_type = request.form.get('property_type', property_obj.property_type)
            property_obj.description = request.form.get('description', property_obj.description)
            
            # Rooms
            property_obj.bedrooms = int(request.form.get('bedrooms', property_obj.bedrooms or 0)) if request.form.get('bedrooms') else None
            property_obj.sitting_rooms = int(request.form.get('sitting_rooms', property_obj.sitting_rooms or 0)) if request.form.get('sitting_rooms') else None
            property_obj.toilets = int(request.form.get('toilets', property_obj.toilets or 0)) if request.form.get('toilets') else None
            property_obj.total_rooms = int(request.form.get('total_rooms', property_obj.total_rooms or 0)) if request.form.get('total_rooms') else None
            property_obj.floor_level = request.form.get('floor_level', property_obj.floor_level)
            
            # Location
            property_obj.house_number = request.form.get('house_number', property_obj.house_number)
            property_obj.street = request.form.get('street', property_obj.street)
            property_obj.community = request.form.get('community', property_obj.community)
            property_obj.local_government = request.form.get('local_government', property_obj.local_government)
            property_obj.state = request.form.get('state', property_obj.state)
            
            # Pricing
            property_obj.amount = float(request.form.get('amount', property_obj.amount or 0)) if request.form.get('amount') else None
            property_obj.rent_duration = request.form.get('rent_duration', property_obj.rent_duration)
            
            # Features (checkboxes)
            features = ['parking_space', 'running_water', 'electricity_supply', 'water_heater',
                       'air_conditioning', 'kitchen_cabinet', 'wardrobe', 'balcony',
                       'fenced_compound', 'security_guard', 'generator', 'solar_power', 'internet_ready']
            for feature in features:
                setattr(property_obj, feature, 'Y' if request.form.get(feature) == 'Y' else 'N')
            
            # Rules
            property_obj.pets_allowed = 'Y' if request.form.get('pets_allowed') == 'Y' else 'N'
            property_obj.smoking_allowed = 'Y' if request.form.get('smoking_allowed') == 'Y' else 'N'
            
            # Condition & Furnishing
            property_obj.apartment_condition = request.form.get('apartment_condition', property_obj.apartment_condition)
            property_obj.furnishing_status = request.form.get('furnishing_status', property_obj.furnishing_status)
            
            # Video - only update if new video provided or skip is checked
            video_data = request.form.get('video_data', '')
            skip_video = request.form.get('skip_video', '')
            
            if video_data:
                property_obj.video = video_data
                property_obj.video_duration = 90
            elif skip_video == '1' and property_obj.video:
                # Keep existing video
                pass
            elif not property_obj.video:
                # No video and no skip - keep as is
                pass
            
            db.session.commit()
            flash(f'✅ "{property_obj.title}" updated successfully!', 'success')
            
            # Redirect based on role
            if current_user.role == 'Admin':
                return redirect(url_for('admin_dashboard', tab='properties'))
            else:
                return redirect(url_for('dashboard'))
                
        except Exception as e:
            db.session.rollback()
            flash(f'❌ Update failed: {str(e)}', 'error')
            # Stay on the edit page to show error
            return render_template('forms/property_form.html', property=property_obj)

    # GET request - render the form
    print(f"✅ Loading edit form for property ID: {property_id}")
=======

@app.route('/edit-property/<int:property_id>', methods=['GET', 'POST'])
@login_required
def edit_property(property_id):
    if current_user.role != 'Admin':
        flash('Access denied! Admins only.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    property_obj = Property.query.get_or_404(property_id)

    if request.method == 'POST':
        # A. Property Details
        property_obj.property_type = request.form['property_type']
        property_obj.bedrooms = int(request.form['bedrooms']) if request.form['bedrooms'] else None
        property_obj.sitting_rooms = int(request.form['sitting_rooms']) if request.form['sitting_rooms'] else None
        property_obj.toilets = int(request.form['toilets']) if request.form['toilets'] else None
        property_obj.total_rooms = int(request.form['total_rooms']) if request.form['total_rooms'] else None
        property_obj.floor_level = request.form['floor_level']
        property_obj.description = request.form['description']
        
        # B. Location Details
        property_obj.house_number = request.form['house_number']
        property_obj.street = request.form['street']
        property_obj.community = request.form['community']
        property_obj.local_government = request.form['local_government']
        property_obj.state = request.form['state']
        
        # C. Pricing
        property_obj.amount = float(request.form['amount'])
        property_obj.rent_duration = request.form['rent_duration']
        
        # D. Features (checkboxes default to 'N')
        property_obj.parking_space = request.form.get('parking_space', 'N')
        property_obj.running_water = request.form.get('running_water', 'N')
        property_obj.electricity_supply = request.form.get('electricity_supply', 'N')
        property_obj.water_heater = request.form.get('water_heater', 'N')
        property_obj.air_conditioning = request.form.get('air_conditioning', 'N')
        property_obj.kitchen_cabinet = request.form.get('kitchen_cabinet', 'N')
        property_obj.wardrobe = request.form.get('wardrobe', 'N')
        property_obj.balcony = request.form.get('balcony', 'N')
        property_obj.fenced_compound = request.form.get('fenced_compound', 'N')
        property_obj.security_guard = request.form.get('security_guard', 'N')
        property_obj.generator = request.form.get('generator', 'N')
        property_obj.solar_power = request.form.get('solar_power', 'N')
        property_obj.internet_ready = request.form.get('internet_ready', 'N')
        
        # E. Condition & Furnishing
        property_obj.apartment_condition = request.form['apartment_condition']
        property_obj.furnishing_status = request.form['furnishing_status']
        
        # F. Rules
        property_obj.pets_allowed = request.form.get('pets_allowed', 'N')
        property_obj.smoking_allowed = request.form.get('smoking_allowed', 'N')
        
        # Existing fields (keep these)
        property_obj.title = request.form['title']
        property_obj.location = request.form['location']
        property_obj.price = float(request.form['price'])
        property_obj.video = request.form.get('video_data', '')
        property_obj.video_duration = 90 if request.form.get('video_data') else property_obj.video_duration
        property_obj.is_active = True

        db.session.commit()
        flash(f'✅ "{property_obj.title}" updated successfully!', 'success')
        return redirect(url_for('admin_dashboard', tab='properties'))

>>>>>>> 0c00745035a7153ba7fa0f41cf2d47ac7d9245b0
    return render_template('forms/property_form.html', property=property_obj)

@app.route('/toggle-property/<int:property_id>', methods=['POST'])
@login_required
def toggle_property(property_id):
    property_obj = Property.query.filter_by(
        id=property_id, renter_id=current_user.id
    ).first_or_404()
    property_obj.is_active = not property_obj.is_active
    status = "Taken" if not property_obj.is_active else "Active"
    db.session.commit()
    flash(f'✅ Property marked as {status}!', 'success')
    return redirect(url_for('dashboard'))


@app.route('/delete-property/<int:property_id>', methods=['POST'])
@login_required
def delete_property(property_id):
    property_obj = Property.query.filter_by(
        id=property_id, renter_id=current_user.id
    ).first_or_404()
    title = property_obj.title
    db.session.delete(property_obj)
    db.session.commit()
    flash(f'✅ "{title}" deleted permanently!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/admin/delete-property/<int:prop_id>', methods=['POST'])
@login_required
def admin_delete_property(prop_id):
    if current_user.role != 'Admin':
        return jsonify({'success': False, 'error': 'Admin only!'}), 403
    
    property_obj = Property.query.get_or_404(prop_id)
    title = property_obj.title
    try:
        db.session.delete(property_obj)
        db.session.commit()
        return jsonify({'success': True, 'message': f'Property "{title}" deleted'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/admin/user/<int:user_id>')
@login_required
def get_user(user_id):
    if current_user.role != 'Admin':
        return jsonify({'error': 'Access denied - Admin only!'}), 403

    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        return jsonify({'error': 'Cannot edit yourself!'}), 400

    return jsonify(user_to_dict(user))


@app.route('/admin/update-user/<int:user_id>', methods=['POST'])
@login_required
def update_user_ajax(user_id):
    if current_user.role != 'Admin':
        return jsonify({'success': False, 'error': 'Access denied - Admin only!'}), 403

    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        return jsonify({'success': False, 'error': 'Cannot edit yourself!'}), 400

    try:
        data = request.get_json()

        user.name = data.get('name', user.name) or ''
        user.role = data.get('role', user.role) or 'User'
        user.phone = data.get('phone', user.phone) or ''

        new_email = data.get('email', user.email)
        if new_email != user.email:
            existing_user = User.query.filter_by(email=new_email).first()
            if existing_user and existing_user.id != user.id:
                return jsonify({'success': False, 'error': 'Email already exists!'}), 400
            user.email = new_email

        expiry_str = data.get('subscription_expiry')
        if expiry_str:
            user.subscription_expiry = date.fromisoformat(expiry_str)
        else:
            user.subscription_expiry = None

        db.session.commit()
        return jsonify({
            'success': True,
            'message': f'User "{user.name}" updated successfully!',
            'user': user_to_dict(user)
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/admin/delete-user/<int:user_id>', methods=['POST'])
@login_required
def delete_user_ajax(user_id):
    if current_user.role != 'Admin':
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'success': False, 'error': 'Access denied - Admin only!'}), 403
        flash('Access denied - Admin only!', 'error')
        return redirect(url_for('admin_dashboard'))

    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'success': False, 'error': 'Cannot delete yourself!'}), 400
        flash('Cannot delete yourself!', 'error')
        return redirect(url_for('admin_dashboard'))

    try:
        # Delete related data first (Transactions, Properties)
        Transaction.query.filter_by(user_id=user.id).delete()
        properties_count = Property.query.filter_by(renter_id=user.id).count()
        Property.query.filter_by(renter_id=user.id).delete()

        db.session.delete(user)
        db.session.commit()

        message = f'✅ User "{user.name or user.email}" deleted! ({properties_count} properties also deleted)'
        
        # 🔥 AJAX vs Regular request
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'success': True, 'message': message})
        else:
            flash(message, 'success')
            return redirect(url_for('admin_dashboard'))
        
    except Exception as e:
        db.session.rollback()
        error_msg = f'❌ Delete failed: {str(e)}'
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'success': False, 'error': error_msg}), 500
        else:
            flash(error_msg, 'error')
            return redirect(url_for('admin_dashboard'))


# ---------------- EDIT USER (ADMIN – FORM) ----------------
# ---------------- EDIT USER (ADMIN – FORM) ----------------
@app.route('/edit-user/<int:user_id>', methods=['GET', 'POST'])
@login_required
def edit_user(user_id):
    if current_user.role != 'Admin':
        flash('Access denied - Admin only!', 'error')
        return redirect(url_for('admin_dashboard'))

    user = User.query.get_or_404(user_id)

    if user.id == current_user.id:
        flash('You cannot edit yourself!', 'warning')
        return redirect(url_for('admin_dashboard'))

    form = EditUserForm(obj=user)

    # Lock NIN field (cannot be edited after signup)
    form.nin.render_kw = {'readonly': True}

    if form.validate_on_submit():
        try:
            # ---------------- BASIC FIELDS ----------------
            user.name = form.name.data
            user.email = form.email.data.lower().strip()
            user.phone = form.phone.data
            user.dob = form.dob.data
            user.role = form.role.data
            user.subscription_expiry = form.subscription_expiry.data

            # ---------------- PROFILE IMAGE (SAFE) ----------------
            from werkzeug.datastructures import FileStorage

            image = form.profile_image.data
            if isinstance(image, FileStorage) and image.filename:
                filename = secure_filename(image.filename)
                ext = filename.rsplit('.', 1)[-1].lower()

                if ext not in ['jpg', 'jpeg', 'png']:
                    flash('Only JPG and PNG images are allowed!', 'error')
                    return redirect(request.url)

                new_filename = f"user_{user.id}_{int(time.time())}.{ext}"
                save_path = os.path.join(
                    app.root_path,
                    'static',
                    'uploads',
                    'profiles',
                    new_filename
                )

                os.makedirs(os.path.dirname(save_path), exist_ok=True)
                image.save(save_path)

                # Store filename ONLY
                user.profile_image = new_filename

            db.session.commit()
            flash(f'✅ User "{user.name}" updated successfully!', 'success')
            return redirect(url_for('admin_dashboard'))

        except Exception as e:
            db.session.rollback()
            flash(f'❌ Update failed: {str(e)}', 'error')

    return render_template(
        'forms/edit_user.html',
        form=form,
        user=user
    )


@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'Admin':
        return redirect(url_for('admin_dashboard'))
    elif current_user.role in ['Renter', 'Agent']:
        properties = Property.query.filter_by(renter_id=current_user.id).all()
        return render_template(
            'dashboards/renter.html',
            properties=properties,
            current_user=current_user
        )
    elif current_user.role == 'Rentee':
        if current_user.is_subscribed():
            return redirect(url_for('browse_properties'))
        else:
            return redirect(url_for('subscribe'))

    return '<h1>Invalid role</h1>'


@app.route('/browse')
@app.route('/properties')
@login_required
def browse_properties():
    if current_user.role == 'Rentee' and not current_user.is_subscribed():
        flash('⚠️ Active subscription required!', 'warning')
        return redirect(url_for('subscribe'))

    # Get search parameters - MAKE THEM OPTIONAL
    title = request.args.get('title', '').lower().strip()
    search = request.args.get('search', '').lower().strip()
    location = request.args.get('location', '').lower().strip()
    property_type = request.args.get('property_type', '').strip()
    bedrooms = request.args.get('bedrooms', '').strip()
    min_price = request.args.get('min_price', '').strip()
    max_price = request.args.get('max_price', '').strip()

    # Get ALL active properties first
    all_properties = Property.query.filter_by(is_active=True).order_by(Property.created_at.desc()).all()
    
    filtered_properties = []
    for prop in all_properties:
        matches = True

        # 1. Title search (optional)
        if title and title not in (prop.title or '').lower():
            matches = False

        # 2. General search (optional)
        if search and search not in (prop.title or '').lower() and search not in (prop.location or '').lower():
            matches = False

        # 3. Property type (optional)
        if property_type and property_type != (prop.property_type or ''):
            matches = False

        # 4. Bedrooms (optional + flexible)
        if bedrooms:
            try:
                prop_beds = int(prop.bedrooms or 0)
                if bedrooms != '4' and prop_beds != int(bedrooms):
                    matches = False
                elif bedrooms == '4' and prop_beds < 4:
                    matches = False
            except:
                pass  # Skip invalid bedroom values

        # 5. Location (optional - search multiple fields)
        if location:
            full_address = f"{prop.location or ''} {prop.local_government or ''} {prop.state or ''}".lower()
            if location not in full_address:
                matches = False

        # 6. Price range (optional)
        try:
            prop_price = float(prop.price or 0)
            if min_price and float(min_price) > 0 and prop_price < float(min_price):
                matches = False
            if max_price and float(max_price) > 0 and prop_price > float(max_price):
                matches = False
        except:
            pass

        if matches:
            filtered_properties.append(prop)

    # DEBUG: Print counts
    print(f"Total properties: {len(all_properties)}")
    print(f"Filtered: {len(filtered_properties)}")
    print(f"Search params: title={title}, type={property_type}, beds={bedrooms}")

    return render_template(
        'dashboards/rentee.html',
        properties=filtered_properties,
        all_properties=all_properties,  # Pass ALL for count
        title=title, search=search, location=location,
        property_type=property_type, bedrooms=bedrooms,
        min_price=min_price, max_price=max_price,
        current_user=current_user
    )


@app.route('/subscribe', methods=['GET', 'POST'])
@login_required
def subscribe():
    if request.method == 'POST':
        if current_user.role == 'Renter':
            amount, days = 10000, 30
        elif current_user.role == 'Rentee':
            amount, days = 5000, 2
        else:
            amount, days = 5000, 2

        current_user.last_payment_date = date.today()
        current_user.subscription_expiry = date.today() + timedelta(days=days)

        transaction = Transaction(
            user_id=current_user.id,
            amount=amount,
            plan_days=days
        )
        db.session.add(transaction)
        db.session.commit()

        flash(
            f'✅ Payment successful! ₦{amount:,} - Active until '
            f'{current_user.subscription_expiry.strftime("%m/%d/%Y")}',
            'success'
        )

        if current_user.role == 'Rentee':
            return redirect(url_for('browse_properties'))
        elif current_user.role in ['Renter', 'Agent']:
            return redirect(url_for('dashboard'))

    return render_template('forms/subscribe.html', current_user=current_user)


@app.route('/add-property', methods=['GET', 'POST'])
@login_required
@subscription_required
def add_property():
    if request.method == 'POST':
        property_obj = Property(
            # New fields
            property_type=request.form['property_type'],
            bedrooms=int(request.form['bedrooms']) if request.form['bedrooms'] else None,
            sitting_rooms=int(request.form['sitting_rooms']) if request.form['sitting_rooms'] else None,
            toilets=int(request.form['toilets']) if request.form['toilets'] else None,
            total_rooms=int(request.form['total_rooms']) if request.form['total_rooms'] else None,
            floor_level=request.form['floor_level'],
            description=request.form['description'],
            house_number=request.form['house_number'],
            street=request.form['street'],
            community=request.form['community'],
            local_government=request.form['local_government'],
            state=request.form['state'],
            amount=float(request.form['amount']),
            rent_duration=request.form['rent_duration'],
            apartment_condition=request.form['apartment_condition'],
            furnishing_status=request.form['furnishing_status'],
            # Features (checkboxes default to 'N')
            parking_space=request.form.get('parking_space', 'N'),
            running_water=request.form.get('running_water', 'N'),
            electricity_supply=request.form.get('electricity_supply', 'N'),
            water_heater=request.form.get('water_heater', 'N'),
            air_conditioning=request.form.get('air_conditioning', 'N'),
            kitchen_cabinet=request.form.get('kitchen_cabinet', 'N'),
            wardrobe=request.form.get('wardrobe', 'N'),
            balcony=request.form.get('balcony', 'N'),
            fenced_compound=request.form.get('fenced_compound', 'N'),
            security_guard=request.form.get('security_guard', 'N'),
            generator=request.form.get('generator', 'N'),
            solar_power=request.form.get('solar_power', 'N'),
            internet_ready=request.form.get('internet_ready', 'N'),
            pets_allowed=request.form.get('pets_allowed', 'N'),
            smoking_allowed=request.form.get('smoking_allowed', 'N'),
            # Existing fields
            title=request.form['title'],
            location=request.form['location'],
            price=float(request.form['price']),
            video=request.form.get('video_data', ''),
            video_duration=90 if request.form.get('video_data') else 0,
            renter=current_user
        )
        db.session.add(property_obj)
        db.session.commit()
        flash(f'✅ Property added with full details!', 'success')
        return redirect(url_for('dashboard'))

    return render_template('forms/property_form.html', property=None)



@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


if __name__ == '__main__':
    print(f"📁 Database: {DATABASE_PATH}")
    with app.app_context():
        db.create_all()
    create_test_users()
    print("🚀 Starting PropRent Admin Dashboard on http://127.0.0.1:5000")
<<<<<<< HEAD
    print("⚡ Quick Login available at http://127.0.0.1:5000/quick-login")
    print("👤 Test credentials:")
    print("   Admin: admin@proprent.com / admin123")
    print("   Landlords: landlord1-3@proprent.com / password123")
    print("   Renters: renter1-2@proprent.com / password123")
    app.run(debug=True, host='127.0.0.1', port=5000)
=======
    print("👤 Test users: admin@proprent.com (admin), renter@test.com (renter123)")
    app.run(debug=True, host='127.0.0.1', port=5000)
>>>>>>> 0c00745035a7153ba7fa0f41cf2d47ac7d9245b0
