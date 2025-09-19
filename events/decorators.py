from fastapi import HTTPException, status
from functools import wraps
from core.permissions.rbac import check_event_type_permission

def require_event_type_permission(func):
    """Decorator to check if user has permission to create specific event type."""
    @wraps(func)
    async def wrapper(current_user: dict, event, *args, **kwargs):
        if not check_event_type_permission(current_user, event.event_type):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"You don't have permission to create {event.event_type} events"
            )
        return await func(current_user=current_user, event=event, *args, **kwargs)
    return wrapper