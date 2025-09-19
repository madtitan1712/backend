from datetime import datetime, timedelta
from fastapi import HTTPException, status
from users.security import hash_password, verify_password, create_access_token, create_refresh_token
from users.schemas import UserCreate, ProfileUpdate
from core.database import users_collection, refresh_tokens_collection

# -----------------------------
# Register User
# -----------------------------
async def register_user(user: UserCreate):
    # Check if user exists
    existing_user = await users_collection.find_one({"email": user.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
        
    # Validate role - only allow student or alumni for self-registration
    # Admin creation should be handled separately by existing admins
    if user.role not in ["student", "alumni"]:
        raise HTTPException(status_code=400, detail="Invalid role. Must be 'student' or 'alumni'")

    # Create user data
    user_data = user.dict()
    user_data["password_hash"] = hash_password(user.password)
    user_data.pop("password")
    user_data.update({
        "is_active": True,
        "is_verified": False,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "last_login": None
    })
    
    # Insert into MongoDB
    await users_collection.insert_one(user_data)
    
    # Return user data (without _id field)
    user_data.pop("_id", None)
    return user_data

# -----------------------------
# Login User (OAuth2 form-data)
# -----------------------------
async def login_user(username: str, password: str):
    # Find user in MongoDB
    db_user = await users_collection.find_one({"email": username})
    if not db_user or not verify_password(password, db_user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    # Update last login
    await users_collection.update_one(
        {"email": username},
        {"$set": {"last_login": datetime.utcnow()}}
    )
    
    # Create tokens
    access_token = create_access_token({"sub": username})
    refresh_token = create_refresh_token({"sub": username})
    
    # Store refresh token in MongoDB
    expires_at = datetime.utcnow() + timedelta(days=7)  # Match REFRESH_TOKEN_EXPIRE_DAYS
    await refresh_tokens_collection.insert_one({
        "token": refresh_token,
        "user_email": username,
        "expires_at": expires_at
    })

    # Return user without _id field for serialization
    db_user_dict = dict(db_user)
    db_user_dict.pop("_id", None)
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": db_user_dict
    }

# -----------------------------
# Update Profile
# -----------------------------
async def update_profile(current_user: dict, update: ProfileUpdate):
    update_data = {k: v for k, v in update.dict().items() if v is not None}
    update_data["updated_at"] = datetime.utcnow()
    
    # Update user in MongoDB
    await users_collection.update_one(
        {"email": current_user["email"]},
        {"$set": update_data}
    )
    
    # Get updated user
    updated_user = await users_collection.find_one({"email": current_user["email"]})
    updated_user_dict = dict(updated_user)
    updated_user_dict.pop("_id", None)
    
    return updated_user_dict

async def refresh_access_token(refresh_token: str):
    # Find refresh token in MongoDB
    token_doc = await refresh_tokens_collection.find_one({"token": refresh_token})
    if not token_doc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    
    # Check if token has expired
    if token_doc["expires_at"] < datetime.utcnow():
        await refresh_tokens_collection.delete_one({"token": refresh_token})
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired")
    
    # Create new access token
    username = token_doc["user_email"]
    access_token = create_access_token({"sub": username})
    
    return {"access_token": access_token, "token_type": "bearer"}