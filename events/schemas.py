from typing import List, Optional
from pydantic import BaseModel
from enum import Enum
from datetime import datetime

class EventType(str, Enum):
    job_posting = "job_posting"
    internship = "internship"
    webinar = "webinar"
    workshop = "workshop"
    career_fair = "career_fair"
    college_event = "college_event"
    other = "other"

class EventVisibility(str, Enum):
    public = "public"
    students_only = "students_only"
    alumni_only = "alumni_only"
    faculty_only = "faculty_only"

class LocationType(str, Enum):
    online = "online"
    offline = "offline"
    hybrid = "hybrid"

class RSVPStatus(str, Enum):
    interested = "interested"
    going = "going"
    not_going = "not_going"

class UserInfo(BaseModel):
    user_id: str
    role: str
    name: str

class EventLocation(BaseModel):
    type: LocationType
    address: Optional[str] = None
    online_link: Optional[str] = None

class EventSchedule(BaseModel):
    start_time: datetime
    end_time: datetime
    timezone: str

class EventAttendee(BaseModel):
    user_id: str
    status: RSVPStatus

class EventResource(BaseModel):
    title: str
    file_url: str

class EventCreate(BaseModel):
    title: str
    description: str
    event_type: EventType
    location: EventLocation
    schedule: EventSchedule
    tags: List[str] = []
    visibility: EventVisibility = EventVisibility.public

class EventResponse(BaseModel):
    id: str
    title: str
    description: str
    event_type: EventType
    created_by: UserInfo
    location: EventLocation
    schedule: EventSchedule
    tags: List[str]
    attendees: List[EventAttendee] = []
    resources: List[EventResource] = []
    visibility: EventVisibility
    is_active: bool
    created_at: datetime
    updated_at: datetime

class RSVP(BaseModel):
    status: RSVPStatus

class ResourceCreate(BaseModel):
    title: str
    file_url: str
