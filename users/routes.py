from fastapi import APIRouter, Depends, Form, File, UploadFile, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from users.schemas import UserCreate, UserResponse, ProfileUpdate, ResumeUploadResponse, SimilarUsersResponse
from users.service import register_user, login_user, update_profile
from core.database import vectors_collection
from core.database import database
from test import ResumeProcessor
import aiofiles
from pathlib import Path
import numpy as np
from users.security import get_current_user
from datetime import datetime

router = APIRouter(prefix="/users", tags=["Users"])

# Initialize ResumeProcessor once
resume_processor = ResumeProcessor()
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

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
# Update user profile

@router.put("/update", response_model=UserResponse)
async def update_user(update: ProfileUpdate, current_user: UserResponse = Depends(get_current_user)):
    return await update_profile(current_user, update)

# -----------------------------
# Upload Resume to Profile
# -----------------------------
@router.post("/upload-resume", response_model=ResumeUploadResponse)
async def upload_resume(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    """
    Upload a resume PDF to the user's profile, process it, and store vector embedding.
    """
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    # Save file
    file_extension = Path(file.filename).suffix
    unique_filename = f"{current_user['email']}_{file.filename}"
    file_path = UPLOAD_DIR / unique_filename
    async with aiofiles.open(file_path, 'wb') as f:
        content = await file.read()
        await f.write(content)

    # Process resume and create embedding
    result = resume_processor.process_resume(current_user['email'], str(file_path))
    if not result or 'embeddings' not in result:
        raise HTTPException(status_code=400, detail="Failed to process resume or create embedding")

    # Extract the combined embedding for similarity matching
    embeddings = result['embeddings']
    if 'combined' not in embeddings:
        raise HTTPException(status_code=400, detail="Failed to create combined embedding")
    
    combined_embedding = embeddings['combined'].tolist()  # Convert numpy array to list for MongoDB
    
    # Store embedding in vectors collection
    await vectors_collection.update_one(
        {"email": current_user['email']},
        {"$set": {
            "embedding": combined_embedding, 
            "updated_at": datetime.now().isoformat(),
            "resume_sections": result['resume_data']['sections']
        }},
        upsert=True
    )

    return ResumeUploadResponse(
        message="Resume uploaded and processed successfully", 
        email=current_user['email']
    )

# -----------------------------
# Find Similar Users by Resume
# -----------------------------
@router.get("/similar-users", response_model=SimilarUsersResponse)
async def find_similar_users(current_user: dict = Depends(get_current_user), limit: int = 5):
    """
    Return similar users based on the current user's resume embedding.
    """
    # Get current user's embedding
    user_vector_doc = await vectors_collection.find_one({"email": current_user['email']})
    if not user_vector_doc or 'embedding' not in user_vector_doc:
        raise HTTPException(status_code=404, detail="No resume embedding found for current user")
    user_embedding = np.array(user_vector_doc['embedding'])

    # Get all other users' embeddings
    cursor = vectors_collection.find({"email": {"$ne": current_user['email']}})
    similarities = []
    async for doc in cursor:
        other_embedding = np.array(doc['embedding'])
        # Cosine similarity
        sim = float(np.dot(user_embedding, other_embedding) / (np.linalg.norm(user_embedding) * np.linalg.norm(other_embedding)))
        similarities.append({
            "email": doc['email'],
            "similarity": round(sim, 4)
        })

    # Sort by similarity and return top N
    similarities.sort(key=lambda x: x['similarity'], reverse=True)
    return SimilarUsersResponse(similar_users=similarities[:limit])
