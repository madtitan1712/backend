"""
Script to create an admin user directly in the database.
This bypasses the API restriction that prevents admin users from being created through registration.

Before running:
1. Make sure MongoDB is running
2. Install required packages:
   pip install pymongo passlib
"""

try:
    from pymongo import MongoClient
    from datetime import datetime
    from passlib.context import CryptContext
except ImportError as e:
    print(f"ERROR: Missing required package: {e}")
    print("Please install required packages using:")
    print("pip install pymongo passlib")
    import sys
    sys.exit(1)

# MongoDB connection
MONGO_URI = "mongodb://localhost:27017"
DATABASE_NAME = "alumni_app_test"

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Admin user details
ADMIN_USER = {
    "email": "admin@test.com",
    "password": "admin123",
    "full_name": "Admin User",
    "role": "admin"
}

def create_admin_user():
    try:
        # Connect to MongoDB
        client = MongoClient(MONGO_URI)
        db = client[DATABASE_NAME]
        users_collection = db.users
        
        # Check if user exists
        existing = users_collection.find_one({"email": ADMIN_USER["email"]})
        if existing:
            print(f"Admin user {ADMIN_USER['email']} already exists in database")
            return
        
        # Prepare user document
        user_data = ADMIN_USER.copy()
        user_data["password_hash"] = pwd_context.hash(user_data.pop("password"))
        user_data.update({
            "is_active": True,
            "is_verified": True,
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
            "last_login": None
        })
        
        # Insert into database
        users_collection.insert_one(user_data)
        print(f"Admin user {ADMIN_USER['email']} created successfully")
        
    except Exception as e:
        print(f"Error creating admin user: {e}")

if __name__ == "__main__":
    create_admin_user()