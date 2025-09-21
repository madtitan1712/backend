from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import IndexModel, ASCENDING
from datetime import datetime

# MongoDB connection string - replace with your actual connection string
MONGO_URI = "mongodb://localhost:27017"
DATABASE_NAME = "alumni_app_test"

# Database client
client = AsyncIOMotorClient(MONGO_URI)
database = client[DATABASE_NAME]


# Collections
users_collection = database.users
refresh_tokens_collection = database.refresh_tokens
events_collection = database.events
vectors_collection = database.vectors

async def init_db():
    """Initialize database with required indexes"""
    # Create unique index on email for users
    await users_collection.create_index("email", unique=True)
    
    # Create index on refresh tokens
    await refresh_tokens_collection.create_index("token", unique=True)
    await refresh_tokens_collection.create_index("expires_at")
    
    # You mentioned events collection - we'll add an index for it too
    await events_collection.create_index("created_at")
    
    # Create index on email for vectors collection
    await vectors_collection.create_index("email", unique=True)