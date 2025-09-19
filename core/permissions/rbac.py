from enum import Enum
from typing import Set, Dict, List
from fastapi import HTTPException, status
from functools import wraps

# Define permissions as enums
class Permission(str, Enum):
    # Event permissions
    CREATE_EVENT = "create_event"
    UPDATE_EVENT = "update_event"
    DELETE_EVENT = "delete_event"
    CREATE_JOB_POSTING = "create_job_posting"
    CREATE_INTERNSHIP = "create_internship"
    CREATE_WEBINAR = "create_webinar"
    CREATE_WORKSHOP = "create_workshop"
    CREATE_CAREER_FAIR = "create_career_fair"
    CREATE_COLLEGE_EVENT = "create_college_event"
    
    # RSVP permissions
    RSVP_EVENT = "rsvp_event"
    
    # Admin permissions
    MANAGE_USERS = "manage_users"
    VIEW_ALL_DATA = "view_all_data"
    CREATE_ANY_EVENT = "create_any_event"

# Role-based permissions
ROLE_PERMISSIONS: Dict[str, List[Permission]] = {
    "student": [
        Permission.RSVP_EVENT,
    ],
    "alumni": [
        Permission.RSVP_EVENT,
        Permission.CREATE_JOB_POSTING,
        Permission.CREATE_INTERNSHIP,
        Permission.CREATE_WEBINAR,
        Permission.UPDATE_EVENT,  # Alumni can update their own events
        Permission.DELETE_EVENT,  # Alumni can delete their own events
    ],
    "admin": [
        Permission.RSVP_EVENT,
        Permission.CREATE_ANY_EVENT,
        Permission.UPDATE_EVENT,
        Permission.DELETE_EVENT,
        Permission.MANAGE_USERS,
        Permission.VIEW_ALL_DATA,
    ]
}

# Event type mapping to required permissions
EVENT_TYPE_PERMISSIONS = {
    "job_posting": Permission.CREATE_JOB_POSTING,
    "internship": Permission.CREATE_INTERNSHIP,
    "webinar": Permission.CREATE_WEBINAR,
    "workshop": Permission.CREATE_WORKSHOP,
    "career_fair": Permission.CREATE_CAREER_FAIR,
    "college_event": Permission.CREATE_COLLEGE_EVENT,
}

def has_permission(user: dict, permission: Permission) -> bool:
    """Check if a user has a specific permission based on their role."""
    if not user or not user.get("role"):
        return False
    
    user_role = user["role"]
    role_permissions = ROLE_PERMISSIONS.get(user_role, [])
    
    # Admin has all permissions
    if user_role == "admin" or Permission.VIEW_ALL_DATA in role_permissions:
        return True
    
    return permission in role_permissions

def check_event_type_permission(user: dict, event_type: str) -> bool:
    """Check if a user has permission to create a specific event type."""
    # Admin can create any event type
    if user.get("role") == "admin" or has_permission(user, Permission.CREATE_ANY_EVENT):
        return True
    
    # Get the required permission for this event type
    required_permission = EVENT_TYPE_PERMISSIONS.get(event_type)
    if not required_permission:
        return False
    
    return has_permission(user, required_permission)

def require_permission(permission: Permission):
    """Decorator to require a specific permission."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            current_user = kwargs.get('current_user')
            if not current_user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication required"
                )
            
            if not has_permission(current_user, permission):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Permission denied: {permission} required"
                )
            
            return await func(*args, **kwargs)
        return wrapper
    return decorator

def can_manage_event(user: dict, event: dict) -> bool:
    """Check if user can manage (update/delete) an event."""
    # Admin can manage any event
    if user.get("role") == "admin":
        return True
    
    # Users can manage their own events
    if event.get("created_by", {}).get("user_id") == user.get("email"):
        return True
    
    return False