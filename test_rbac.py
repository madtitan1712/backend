"""
RBAC Testing Script

This script tests the role-based access control implementation
for the Alumni App. It tests various scenarios to ensure the
permissions work as expected.

Before running this script:
1. Make sure the server is running (uvicorn main:app --reload)
2. Make sure MongoDB is running
3. Install required packages:
   pip install httpx pymongo motor passlib
"""

try:
    import asyncio
    import httpx
    import json
    from datetime import datetime, timedelta
except ImportError as e:
    print(f"ERROR: Missing required package: {e}")
    print("Please install required packages using:")
    print("pip install httpx pymongo motor passlib")
    import sys
    sys.exit(1)
import sys
import pymongo
from motor.motor_asyncio import AsyncIOMotorClient
from passlib.context import CryptContext

# Base URL of the API
BASE_URL = "http://localhost:8000"

# Password hashing for direct DB operations
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# MongoDB connection
MONGO_URI = "mongodb://localhost:27017"
DATABASE_NAME = "alumni_app"

# Test users for different roles
ADMIN_USER = {"email": "admin@test.com", "password": "admin123", "full_name": "Admin User", "role": "admin"}
STUDENT_USER = {"email": "student@test.com", "password": "student123", "full_name": "Student User", "role": "student"}
ALUMNI_USER = {"email": "alumni@test.com", "password": "alumni123", "full_name": "Alumni User", "role": "alumni"}

# Access tokens for each user
tokens = {}

# Helper function to print test results
def print_test_result(test_name, success, message=""):
    if success:
        print(f"✓ {test_name}")
    else:
        print(f"✗ {test_name} - {message}")

async def register_user(user):
    async with httpx.AsyncClient() as client:
        response = await client.post(f"{BASE_URL}/users/register", json=user)
        return response

async def login_user(email, password):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/users/login", 
            data={"username": email, "password": password},
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        return response

async def create_event(token, event_data):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/events/create", 
            json=event_data,
            headers={"Authorization": f"Bearer {token}"}
        )
        return response

async def rsvp_event(token, event_id, status):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/events/{event_id}/rsvp", 
            json={"status": status},
            headers={"Authorization": f"Bearer {token}"}
        )
        return response

async def admin_list_users(token):
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/admin/users", 
            headers={"Authorization": f"Bearer {token}"}
        )
        return response

async def create_admin_directly_in_db(user):
    """Create admin user directly in the database, bypassing API restrictions"""
    try:
        client = AsyncIOMotorClient(MONGO_URI)
        db = client[DATABASE_NAME]
        users_collection = db.users
        
        # Check if user already exists
        existing = await users_collection.find_one({"email": user["email"]})
        if existing:
            print(f"Admin user {user['email']} already exists in database")
            return True
            
        # Prepare user document
        user_data = user.copy()
        user_data["password_hash"] = pwd_context.hash(user_data["password"])
        user_data.pop("password")
        current_time = datetime.now()
        user_data.update({
            "is_active": True,
            "is_verified": True,
            "created_at": current_time,
            "updated_at": current_time,
            "last_login": None
        })
        
        # Insert into database
        await users_collection.insert_one(user_data)
        print(f"Admin user {user['email']} created directly in database")
        return True
    except Exception as e:
        print(f"Error creating admin user in database: {e}")
        return False

async def run_tests():
    # Step 1: Register test users
    print("\n=== Registering Test Users ===")
    
    # Admin user needs to be created directly in the database initially
    # Create admin directly in the database (not through API)
    admin_created = await create_admin_directly_in_db(ADMIN_USER)
    print_test_result(
        "Create admin user directly in database", 
        admin_created,
        message="Check database connection and permissions"
    )
    
    response = await register_user(STUDENT_USER)
    print_test_result(
        "Register student user", 
        response.status_code in [200, 201], 
        message=f"Status: {response.status_code}, Response: {response.text}"
    )
    
    response = await register_user(ALUMNI_USER)
    print_test_result(
        "Register alumni user", 
        response.status_code in [200, 201], 
        message=f"Status: {response.status_code}, Response: {response.text}"
    )
    
    # Step 2: Login with each user
    print("\n=== Login Tests ===")
    for user in [ADMIN_USER, STUDENT_USER, ALUMNI_USER]:
        response = await login_user(user["email"], user["password"])
        success = response.status_code == 200
        if success:
            data = response.json()
            tokens[user["role"]] = data["access_token"]
        
        print_test_result(
            f"Login as {user['role']}", 
            success, 
            message=f"Status: {response.status_code}, Response: {response.text}"
        )
    
    # Step 3: Test event creation permissions
    print("\n=== Event Creation Permission Tests ===")
    
    # Create test events for different types
    event_types = ["job_posting", "internship", "webinar", "workshop", "career_fair", "college_event"]
    
    # Base event template
    base_event = {
        "title": "Test Event",
        "description": "Test Description",
        "location": {
            "type": "online",
            "online_link": "https://test.com/meeting"
        },
        "schedule": {
            "start_time": (datetime.now() + timedelta(days=1)).isoformat(),
            "end_time": (datetime.now() + timedelta(days=1, hours=2)).isoformat(),
            "timezone": "UTC"
        },
        "tags": ["test"],
        "visibility": "public"
    }
    
    # Test alumni user creating different event types
    for event_type in event_types:
        test_event = base_event.copy()
        test_event["event_type"] = event_type
        test_event["title"] = f"Alumni {event_type.replace('_', ' ').title()}"
        
        response = await create_event(tokens["alumni"], test_event)
        expected_success = event_type in ["job_posting", "internship", "webinar"]
        
        print_test_result(
            f"Alumni creating {event_type}", 
            (response.status_code == 200) == expected_success,
            message=f"Status: {response.status_code}, Response: {response.text}"
        )
    
    # Test student user creating an event (should be forbidden)
    test_event = base_event.copy()
    test_event["event_type"] = "job_posting"
    test_event["title"] = "Student Job Posting"
    
    response = await create_event(tokens["student"], test_event)
    print_test_result(
        "Student creating job posting (should be forbidden)", 
        response.status_code == 403,
        message=f"Status: {response.status_code}, Response: {response.text}"
    )
    
    # Test admin user creating any event type (should be allowed)
    test_event = base_event.copy()
    test_event["event_type"] = "college_event"
    test_event["title"] = "Admin College Event"
    
    if "admin" not in tokens:
        print("⚠️ Admin token not available, skipping admin event creation test")
    else:
        response = await create_event(tokens["admin"], test_event)
        print_test_result(
            "Admin creating college event", 
            response.status_code == 200,
            message=f"Status: {response.status_code}, Response: {response.text}"
        )
    
    # Extract event ID for RSVP tests
    event_id = None
    if response.status_code == 200:
        event_data = response.json()
        event_id = event_data["id"]
    
    # Step 4: Test RSVP permissions
    if event_id:
        print("\n=== RSVP Permission Tests ===")
        
        # Test student RSVP
        if "student" in tokens:
            response = await rsvp_event(tokens["student"], event_id, "going")
            print_test_result(
                "Student RSVP to event", 
                response.status_code == 200,
                message=f"Status: {response.status_code}, Response: {response.text}"
            )
        
        # Test alumni RSVP
        if "alumni" in tokens:
            response = await rsvp_event(tokens["alumni"], event_id, "interested")
            print_test_result(
                "Alumni RSVP to event", 
                response.status_code == 200,
                message=f"Status: {response.status_code}, Response: {response.text}"
            )
    else:
        print("⚠️ No event ID available for RSVP tests, skipping...")
    
    # Step 5: Test admin-specific endpoints
    print("\n=== Admin Endpoints Tests ===")
    
    # Test admin listing all users
    if "admin" in tokens:
        response = await admin_list_users(tokens["admin"])
        print_test_result(
            "Admin listing all users", 
            response.status_code == 200,
            message=f"Status: {response.status_code}, Response: {response.text}"
        )
    else:
        print("⚠️ Admin token not available, skipping admin endpoints test")
    
    # Test non-admin trying to list users (should be forbidden)
    if "alumni" in tokens:
        response = await admin_list_users(tokens["alumni"])
        print_test_result(
            "Alumni trying to access admin endpoint (should be forbidden)", 
            response.status_code == 403,
            message=f"Status: {response.status_code}, Response: {response.text}"
        )
    else:
        print("⚠️ Alumni token not available, skipping alumni forbidden access test")
    
    print("\nRBAC Testing Complete!")

if __name__ == "__main__":
    asyncio.run(run_tests())