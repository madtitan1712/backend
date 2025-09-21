from pydantic import BaseModel, EmailStr
from typing import List, Optional
from datetime import datetime
from enum import Enum

class UserRoles(str, Enum):
    ADMIN = "admin"
    ALUMNI = "alumni"
    STUDENT = "student"

class UserCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str
    role: UserRoles = UserRoles.ALUMNI
    department: Optional[str] = None
    batch_year: Optional[int] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    full_name: str
    email: EmailStr
    role: str
    department: Optional[str] = None
    batch_year: Optional[int] = None
    bio: Optional[str] = None
    skills: Optional[List[str]] = []
    interests: Optional[List[str]] = []
    current_position: Optional[str] = None
    company: Optional[str] = None
    profile_picture_url: Optional[str] = None
    is_active: bool = True
    is_verified: bool = False
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime] = None

class ProfileUpdate(BaseModel):
    bio: Optional[str] = None
    skills: Optional[List[str]] = None
    interests: Optional[List[str]] = None
    current_position: Optional[str] = None
    company: Optional[str] = None
    profile_picture_url: Optional[str] = None

# Resume-related schemas
class ResumeUploadResponse(BaseModel):
    message: str
    email: str
    success: bool = True

class SimilarUser(BaseModel):
    email: str
    similarity: float

class SimilarUsersResponse(BaseModel):
    similar_users: List[SimilarUser]
