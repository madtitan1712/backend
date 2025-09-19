from fastapi import APIRouter, Depends, HTTPException
from events.schemas import EventCreate, EventResponse, RSVP, ResourceCreate
from events.service import create_event, get_event, list_events, update_event, deactivate_event, rsvp_event, list_rsvps, add_resource
from users.security import get_current_user, require_roles
from core.permissions.rbac import has_permission, Permission

router = APIRouter(prefix="/events", tags=["Events"])

@router.post("/create", response_model=EventResponse)
async def create_event_endpoint(event: EventCreate, current_user: dict = Depends(get_current_user)):
    return await create_event(current_user, event)

@router.get("/{event_id}", response_model=EventResponse)
async def get_event_endpoint(event_id: str):
    event = await get_event(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return event

@router.get("/", response_model=list[EventResponse])
async def list_events_endpoint():
    return await list_events()

@router.put("/{event_id}/update", response_model=EventResponse)
async def update_event_endpoint(event_id: str, update_data: dict, current_user: dict = Depends(get_current_user)):
    event = await update_event(event_id, update_data, current_user)
    if not event:
        raise HTTPException(status_code=403, detail="Not allowed or event not found")
    return event

@router.put("/{event_id}/deactivate", response_model=EventResponse)
async def deactivate_event_endpoint(event_id: str, current_user: dict = Depends(get_current_user)):
    event = await deactivate_event(event_id, current_user)
    if not event:
        raise HTTPException(status_code=403, detail="Not allowed or event not found")
    return event

@router.post("/{event_id}/rsvp", response_model=list)
@require_roles(["student", "alumni", "admin"])
async def rsvp_event_endpoint(event_id: str, rsvp: RSVP, current_user: dict = Depends(get_current_user)):
    attendees = await rsvp_event(event_id, current_user, rsvp)
    if attendees is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return attendees

@router.get("/{event_id}/rsvps", response_model=list)
async def list_rsvps_endpoint(event_id: str, status: str = None):
    rsvps = await list_rsvps(event_id, status)
    if rsvps is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return rsvps

@router.post("/{event_id}/resources", response_model=list)
async def add_resource_endpoint(event_id: str, resource: ResourceCreate, current_user: dict = Depends(get_current_user)):
    resources = await add_resource(event_id, resource, current_user)
    if resources is None:
        raise HTTPException(status_code=403, detail="Not allowed or event not found")
    return resources
