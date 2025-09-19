from fastapi import APIRouter, Depends, Form
from fastapi.security import OAuth2PasswordRequestForm
from users.schemas import UserCreate, UserResponse, ProfileUpdate
from users.service import register_user, login_user, update_profile
from users.security import get_current_user

router = APIRouter(prefix="/users", tags=["Users"])

# -----------------------------
# User Registration
# -----------------------------
@router.post("/register", response_model=UserResponse)
async def register(user: UserCreate):
    return await register_user(user)

# -----------------------------
# User Login (OAuth2 form-data)
# -----------------------------
@router.post("/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    return await login_user(form_data.username, form_data.password)

# -----------------------------
# Get current logged-in user
# -----------------------------
@router.get("/me", response_model=UserResponse)
async def me(current_user: UserResponse = Depends(get_current_user)):
    return current_user

# -----------------------------
# Update user profile
# -----------------------------
@router.put("/update", response_model=UserResponse)
async def update_user(update: ProfileUpdate, current_user: UserResponse = Depends(get_current_user)):
    return await update_profile(current_user, update)
