from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Optional
from datetime import datetime

from core.database import users_collection, events_collection
from users.security import get_current_user
from users.schemas import UserCreate, UserResponse
from events.schemas import EventResponse
from core.permissions.rbac import has_permission, Permission

router = APIRouter(prefix="/admin", tags=["Admin"])

# Middleware to check if user is admin
async def admin_required(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required"
        )
    return current_user

# List all users
@router.get("/users", response_model=List[UserResponse])
async def get_all_users(
    current_user: dict = Depends(admin_required),
    skip: int = 0,
    limit: int = 100,
    role: Optional[str] = None
):
    """Get all users in the system. Optionally filter by role."""
    query = {}
    if role:
        query["role"] = role
        
    users_cursor = users_collection.find(query).skip(skip).limit(limit)
    users = []
    async for user in users_cursor:
        user_dict = dict(user)
        user_dict.pop("_id", None)
        users.append(UserResponse(**user_dict))
        
    return users

# Get user by email
@router.get("/users/{email}", response_model=UserResponse)
async def get_user_by_email(email: str, current_user: dict = Depends(admin_required)):
    """Get a specific user by email."""
    user = await users_collection.find_one({"email": email})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    user_dict = dict(user)
    user_dict.pop("_id", None)
    return UserResponse(**user_dict)

# Create a new user (for admin)
@router.post("/users", response_model=UserResponse)
async def create_user(user: UserCreate, current_user: dict = Depends(admin_required)):
    """Create a new user with specified role (admin only)."""
    from users.service import register_user
    return await register_user(user)

# Update user role
@router.put("/users/{email}/role")
async def update_user_role(email: str, role: str, current_user: dict = Depends(admin_required)):
    """Update a user's role."""
    if role not in ["admin", "student", "alumni"]:
        raise HTTPException(status_code=400, detail="Invalid role")
        
    result = await users_collection.update_one(
        {"email": email},
        {"$set": {"role": role, "updated_at": datetime.utcnow()}}
    )
    
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
        
    return {"message": f"User role updated to {role}"}

# Deactivate user
@router.put("/users/{email}/deactivate")
async def deactivate_user(email: str, current_user: dict = Depends(admin_required)):
    """Deactivate a user."""
    result = await users_collection.update_one(
        {"email": email},
        {"$set": {"is_active": False, "updated_at": datetime.utcnow()}}
    )
    
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
        
    return {"message": "User deactivated"}

# Activate user
@router.put("/users/{email}/activate")
async def activate_user(email: str, current_user: dict = Depends(admin_required)):
    """Activate a user."""
    result = await users_collection.update_one(
        {"email": email},
        {"$set": {"is_active": True, "updated_at": datetime.utcnow()}}
    )
    
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
        
    return {"message": "User activated"}

# List all events (with more details for admin)
@router.get("/events", response_model=List[EventResponse])
async def get_all_events(
    current_user: dict = Depends(admin_required),
    skip: int = 0,
    limit: int = 100,
    event_type: Optional[str] = None
):
    """Get all events in the system. Optionally filter by event type."""
    query = {}
    if event_type:
        query["event_type"] = event_type
        
    events_cursor = events_collection.find(query).skip(skip).limit(limit)
    events = []
    async for event in events_cursor:
        event_dict = dict(event)
        event_dict.pop("_id", None)
        events.append(EventResponse(**event_dict))
        
    return events

# Get detailed analytics
@router.get("/analytics")
async def get_analytics(current_user: dict = Depends(admin_required)):
    """Get system analytics."""
    # Count users by role
    user_counts = {}
    roles = ["admin", "student", "alumni"]
    for role in roles:
        user_counts[role] = await users_collection.count_documents({"role": role})
    
    # Count events by type
    event_counts = {}
    event_types = ["job_posting", "internship", "webinar", "workshop", "career_fair", "college_event", "other"]
    for event_type in event_types:
        event_counts[event_type] = await events_collection.count_documents({"event_type": event_type})
    
    # Active vs inactive users
    active_users = await users_collection.count_documents({"is_active": True})
    inactive_users = await users_collection.count_documents({"is_active": False})
    
    # Active vs inactive events
    active_events = await events_collection.count_documents({"is_active": True})
    inactive_events = await events_collection.count_documents({"is_active": False})
    
    return {
        "user_counts": user_counts,
        "event_counts": event_counts,
        "active_users": active_users,
        "inactive_users": inactive_users,
        "active_events": active_events,
        "inactive_events": inactive_events
    }