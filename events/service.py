from datetime import datetime
import uuid
from fastapi import HTTPException, status
from events.schemas import EventCreate, EventResponse, RSVP, ResourceCreate, EventAttendee
from core.database import events_collection
from core.permissions.rbac import check_event_type_permission, can_manage_event

async def create_event(current_user: dict, event: EventCreate):
    # Check if the user has permission to create this type of event
    if not check_event_type_permission(current_user, event.event_type):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You don't have permission to create {event.event_type} events"
        )
        
    event_id = str(uuid.uuid4())
    new_event = EventResponse(
        id=event_id,
        title=event.title,
        description=event.description,
        event_type=event.event_type,
        created_by={"user_id": current_user["email"], "role": current_user["role"], "name": current_user["full_name"]},
        location=event.location,
        schedule=event.schedule,
        tags=event.tags,
        attendees=[],
        resources=[],
        visibility=event.visibility,
        is_active=True,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    
    # Convert to dictionary for MongoDB storage
    event_dict = new_event.dict()
    
    # Insert into MongoDB
    await events_collection.insert_one(event_dict)
    
    return new_event

async def get_event(event_id: str):
    event_dict = await events_collection.find_one({"id": event_id})
    if event_dict:
        return EventResponse(**event_dict)
    return None

async def list_events():
    events_cursor = events_collection.find({})
    events = []
    async for event_dict in events_cursor:
        # Remove MongoDB's _id field which isn't in our schema
        event_dict.pop("_id", None)
        events.append(EventResponse(**event_dict))
    return events

async def update_event(event_id: str, update_data: dict, current_user: dict):
    # First get the event to check permissions
    event_dict = await events_collection.find_one({"id": event_id})
    if not event_dict:
        return None
        
    # Use the permission system to check if user can manage this event
    if not can_manage_event(current_user, event_dict):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to update this event"
        )
    
    # Update the document
    update_data["updated_at"] = datetime.utcnow()
    
    await events_collection.update_one(
        {"id": event_id},
        {"$set": update_data}
    )
    
    # Get and return the updated event
    updated_event_dict = await events_collection.find_one({"id": event_id})
    updated_event_dict.pop("_id", None)
    return EventResponse(**updated_event_dict)

async def deactivate_event(event_id: str, current_user: dict):
    # First get the event to check permissions
    event_dict = await events_collection.find_one({"id": event_id})
    if not event_dict:
        return None
    
    # Use the permission system to check if user can manage this event
    if not can_manage_event(current_user, event_dict):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to deactivate this event"
        )
    
    # Update to deactivate
    await events_collection.update_one(
        {"id": event_id},
        {
            "$set": {
                "is_active": False,
                "updated_at": datetime.utcnow()
            }
        }
    )
    
    # Get and return the updated event
    updated_event_dict = await events_collection.find_one({"id": event_id})
    updated_event_dict.pop("_id", None)
    return EventResponse(**updated_event_dict)

async def rsvp_event(event_id: str, current_user: dict, rsvp: RSVP):
    # First get the event
    event_dict = await events_collection.find_one({"id": event_id})
    if not event_dict:
        return None
    
    # Check if user role is allowed to RSVP
    if current_user.get("role") not in ["student", "alumni", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your role doesn't allow you to RSVP to events"
        )
        
    attendee = {"user_id": current_user["email"], "status": rsvp.status}
    
    # Check if user already in attendees
    attendee_exists = False
    for i, existing in enumerate(event_dict.get("attendees", [])):
        if existing["user_id"] == current_user["email"]:
            # Update existing attendee's status
            await events_collection.update_one(
                {"id": event_id, "attendees.user_id": current_user["email"]},
                {"$set": {"attendees.$.status": rsvp.status}}
            )
            attendee_exists = True
            break
    
    # If user not in attendees, add them
    if not attendee_exists:
        await events_collection.update_one(
            {"id": event_id},
            {
                "$push": {"attendees": attendee},
                "$set": {"updated_at": datetime.utcnow()}
            }
        )
    
    # Get updated attendees list
    updated_event = await events_collection.find_one(
        {"id": event_id},
        {"attendees": 1}
    )
    
    return updated_event.get("attendees", [])

async def list_rsvps(event_id: str, status: str = None):
    event = await events_collection.find_one({"id": event_id})
    if not event:
        return None
    
    attendees = event.get("attendees", [])
    if status:
        return [a for a in attendees if a["status"] == status]
    return attendees

async def add_resource(event_id: str, resource: ResourceCreate, current_user: dict):
    # First get the event to check permissions
    event_dict = await events_collection.find_one({"id": event_id})
    if not event_dict:
        return None
    
    # Use the permission system to check if user can manage this event
    if not can_manage_event(current_user, event_dict):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to add resources to this event"
        )
    
    resource_dict = resource.dict()
    
    # Add the resource
    await events_collection.update_one(
        {"id": event_id},
        {
            "$push": {"resources": resource_dict},
            "$set": {"updated_at": datetime.utcnow()}
        }
    )
    
    # Get updated resources list
    updated_event = await events_collection.find_one(
        {"id": event_id},
        {"resources": 1}
    )
    
    return updated_event.get("resources", [])