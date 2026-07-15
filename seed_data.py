import sqlite3
import os
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
import random

def seed_database():
    db_path = os.path.join('instance', 'proprent.db')
    
    # Ensure instance directory exists
    os.makedirs('instance', exist_ok=True)
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Check if data already exists
    cursor.execute("SELECT COUNT(*) FROM user")
    count = cursor.fetchone()[0]
    
    if count > 0:
        print(f"✅ Database already has {count} users. Skipping seed.")
        conn.close()
        return
    
    # Create tables if they don't exist
    cursor.executescript('''
        CREATE TABLE IF NOT EXISTS user (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            email TEXT UNIQUE,
            phone TEXT,
            password_hash TEXT,
            role TEXT,
            full_name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            subscription_expiry TIMESTAMP,
            is_active BOOLEAN DEFAULT 1,
            profile_image TEXT
        );
        
        CREATE TABLE IF NOT EXISTS property (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            landlord_id INTEGER,
            title TEXT,
            description TEXT,
            price REAL,
            location TEXT,
            bedrooms INTEGER,
            bathrooms INTEGER,
            property_type TEXT,
            is_available BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            image_url TEXT,
            FOREIGN KEY (landlord_id) REFERENCES user(id)
        );
        
        CREATE TABLE IF NOT EXISTS booking (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            property_id INTEGER,
            renter_id INTEGER,
            start_date DATE,
            end_date DATE,
            total_price REAL,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (property_id) REFERENCES property(id),
            FOREIGN KEY (renter_id) REFERENCES user(id)
        );
    ''')
    
    # Create users
    now = datetime.now()
    expiry_6months = now + timedelta(days=180)
    expiry_1year = now + timedelta(days=365)
    
    users = [
        {
            'username': 'admin',
            'email': 'admin@proprent.com',
            'phone': '+1234567890',
            'password': 'admin123',
            'role': 'admin',
            'full_name': 'System Administrator',
            'expiry': expiry_1year
        },
        {
            'username': 'landlord1',
            'email': 'landlord1@proprent.com',
            'phone': '+1234567891',
            'password': 'password123',
            'role': 'landlord',
            'full_name': 'John Smith',
            'expiry': expiry_6months
        },
        {
            'username': 'landlord2',
            'email': 'landlord2@proprent.com',
            'phone': '+1234567892',
            'password': 'password123',
            'role': 'landlord',
            'full_name': 'Sarah Johnson',
            'expiry': expiry_6months
        },
        {
            'username': 'landlord3',
            'email': 'landlord3@proprent.com',
            'phone': '+1234567893',
            'password': 'password123',
            'role': 'landlord',
            'full_name': 'Michael Chen',
            'expiry': expiry_6months
        },
        {
            'username': 'renter1',
            'email': 'renter1@proprent.com',
            'phone': '+1234567894',
            'password': 'password123',
            'role': 'renter',
            'full_name': 'Emily Davis',
            'expiry': expiry_6months
        },
        {
            'username': 'renter2',
            'email': 'renter2@proprent.com',
            'phone': '+1234567895',
            'password': 'password123',
            'role': 'renter',
            'full_name': 'David Wilson',
            'expiry': expiry_6months
        }
    ]
    
    user_ids = {}
    for user in users:
        password_hash = generate_password_hash(user['password'])
        cursor.execute('''
            INSERT INTO user (username, email, phone, password_hash, role, full_name, subscription_expiry, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
        ''', (user['username'], user['email'], user['phone'], password_hash, 
              user['role'], user['full_name'], user['expiry']))
        user_ids[user['username']] = cursor.lastrowid
    
    print(f"✅ Created {len(users)} users")
    
    # Create properties
    properties = [
        {
            'landlord': 'landlord1',
            'title': 'Modern Downtown Apartment',
            'description': 'Spacious 2-bedroom apartment in the heart of downtown. Includes modern appliances, gym access, and 24/7 security.',
            'price': 2500.00,
            'location': '123 Main St, New York, NY 10001',
            'bedrooms': 2,
            'bathrooms': 2,
            'property_type': 'Apartment',
            'image_url': 'https://images.unsplash.com/photo-1522708323590-d24dbb6b0267'
        },
        {
            'landlord': 'landlord1',
            'title': 'Cozy Studio in Brooklyn',
            'description': 'Charming studio with exposed brick walls, perfect for single professionals. Close to subway and trendy cafes.',
            'price': 1800.00,
            'location': '456 Bedford Ave, Brooklyn, NY 11211',
            'bedrooms': 1,
            'bathrooms': 1,
            'property_type': 'Studio',
            'image_url': 'https://images.unsplash.com/photo-1536376072261-38c75010e6c9'
        },
        {
            'landlord': 'landlord2',
            'title': 'Luxury Beachfront Villa',
            'description': 'Stunning 4-bedroom villa with ocean views, private pool, and direct beach access. Fully furnished with high-end finishes.',
            'price': 5500.00,
            'location': '789 Ocean Dr, Malibu, CA 90265',
            'bedrooms': 4,
            'bathrooms': 3,
            'property_type': 'Villa',
            'image_url': 'https://images.unsplash.com/photo-1580587771525-78b9dba3b914'
        },
        {
            'landlord': 'landlord2',
            'title': 'Suburban Family Home',
            'description': 'Beautiful 3-bedroom house with a large backyard, perfect for families. Good school district and quiet neighborhood.',
            'price': 3200.00,
            'location': '321 Oak St, Austin, TX 78701',
            'bedrooms': 3,
            'bathrooms': 2,
            'property_type': 'House',
            'image_url': 'https://images.unsplash.com/photo-1568605114967-8130f3a36994'
        },
        {
            'landlord': 'landlord3',
            'title': 'City Center Loft',
            'description': 'Industrial-style loft with high ceilings and large windows. Walking distance to restaurants, shopping, and entertainment.',
            'price': 2800.00,
            'location': '555 Market St, San Francisco, CA 94105',
            'bedrooms': 2,
            'bathrooms': 1,
            'property_type': 'Loft',
            'image_url': 'https://images.unsplash.com/photo-1502672260266-1c1ef2d93688'
        },
        {
            'landlord': 'landlord3',
            'title': 'Garden Cottage',
            'description': 'Quaint 1-bedroom cottage with a beautiful garden and patio. Perfect for artists or writers seeking inspiration.',
            'price': 1600.00,
            'location': '777 Rose Ln, Portland, OR 97201',
            'bedrooms': 1,
            'bathrooms': 1,
            'property_type': 'Cottage',
            'image_url': 'https://images.unsplash.com/photo-1480074568708-e7b720bb3f09'
        },
        {
            'landlord': 'landlord1',
            'title': 'Penthouse with City Views',
            'description': 'Exclusive penthouse with panoramic city views, rooftop terrace, and smart home features. Premier location.',
            'price': 4200.00,
            'location': '1000 Park Ave, New York, NY 10028',
            'bedrooms': 3,
            'bathrooms': 3,
            'property_type': 'Penthouse',
            'image_url': 'https://images.unsplash.com/photo-1545324418-cc1a3fa10c00'
        }
    ]
    
    property_ids = []
    for prop in properties:
        landlord_id = user_ids[prop['landlord']]
        cursor.execute('''
            INSERT INTO property (landlord_id, title, description, price, location, 
                                 bedrooms, bathrooms, property_type, is_available, image_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
        ''', (landlord_id, prop['title'], prop['description'], prop['price'], 
              prop['location'], prop['bedrooms'], prop['bathrooms'], 
              prop['property_type'], prop['image_url']))
        property_ids.append(cursor.lastrowid)
    
    print(f"✅ Created {len(properties)} properties")
    
    # Create bookings
    bookings = [
        {
            'property_index': 0,
            'renter': 'renter1',
            'start': now + timedelta(days=10),
            'end': now + timedelta(days=17),
            'status': 'confirmed'
        },
        {
            'property_index': 2,
            'renter': 'renter1',
            'start': now + timedelta(days=30),
            'end': now + timedelta(days=37),
            'status': 'pending'
        },
        {
            'property_index': 3,
            'renter': 'renter2',
            'start': now + timedelta(days=5),
            'end': now + timedelta(days=12),
            'status': 'confirmed'
        },
        {
            'property_index': 5,
            'renter': 'renter2',
            'start': now + timedelta(days=20),
            'end': now + timedelta(days=24),
            'status': 'pending'
        }
    ]
    
    for booking in bookings:
        renter_id = user_ids[booking['renter']]
        prop_id = property_ids[booking['property_index']]
        
        # Calculate total price
        cursor.execute("SELECT price FROM property WHERE id = ?", (prop_id,))
        price = cursor.fetchone()[0]
        days = (booking['end'] - booking['start']).days
        total = price * days
        
        cursor.execute('''
            INSERT INTO booking (property_id, renter_id, start_date, end_date, total_price, status)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (prop_id, renter_id, booking['start'].date(), booking['end'].date(), total, booking['status']))
    
    print(f"✅ Created {len(bookings)} bookings")
    
    conn.commit()
    conn.close()
    
    print("✅ Database seeded successfully!")

if __name__ == '__main__':
    seed_database()