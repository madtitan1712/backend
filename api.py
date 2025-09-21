import os
import uuid
import asyncio
from datetime import datetime
from typing import List, Optional, Dict, Any
from pathlib import Path

import uvicorn
from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import aiofiles
import json
import pickle

# Import our existing ResumeProcessor class
from test import ResumeProcessor

# Pydantic models for API requests/responses
class UserInfo(BaseModel):
    user_id: str
    name: Optional[str] = None
    email: Optional[str] = None

class SimilarUser(BaseModel):
    user_id: str
    name: str
    similarity_score: float

class SimilarityResponse(BaseModel):
    query_user: str
    similar_users: List[SimilarUser]

class UploadResponse(BaseModel):
    message: str
    user_id: str
    extracted_name: str
    success: bool

class UserData(BaseModel):
    user_id: str
    name: str
    email: Optional[str] = None
    filename: str
    upload_date: str
    sections: Dict[str, Any]

# Initialize FastAPI app
app = FastAPI(
    title="Resume Similarity API",
    description="API for processing resumes and finding similar candidates",
    version="1.0.0"
)

# Add CORS middleware for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variables
processor = None
UPLOAD_DIR = Path("uploads")
DATA_DIR = Path("data")
EMBEDDINGS_FILE = DATA_DIR / "embeddings.pkl"
USERS_FILE = DATA_DIR / "users.json"

# Create necessary directories
UPLOAD_DIR.mkdir(exist_ok=True)
DATA_DIR.mkdir(exist_ok=True)

def initialize_processor():
    """Initialize the ResumeProcessor with error handling for offline mode."""
    global processor
    try:
        print("Initializing Resume Processor...")
        processor = ResumeProcessor()
        
        # Try to load existing embeddings if they exist
        if EMBEDDINGS_FILE.exists():
            processor.load_embeddings(str(EMBEDDINGS_FILE))
            print(f"Loaded existing embeddings for {len(processor.user_embeddings)} users")
        
        print("Resume Processor initialized successfully")
        return True
    except Exception as e:
        print(f"Failed to initialize Resume Processor: {e}")
        return False

def load_users_data() -> Dict[str, UserData]:
    """Load user metadata from JSON file."""
    if USERS_FILE.exists():
        try:
            with open(USERS_FILE, 'r') as f:
                data = json.load(f)
                return {k: UserData(**v) for k, v in data.items()}
        except Exception as e:
            print(f"Error loading users data: {e}")
    return {}

def save_users_data(users_data: Dict[str, UserData]):
    """Save user metadata to JSON file."""
    try:
        serializable_data = {k: v.dict() for k, v in users_data.items()}
        with open(USERS_FILE, 'w') as f:
            json.dump(serializable_data, f, indent=2)
    except Exception as e:
        print(f"Error saving users data: {e}")

async def save_uploaded_file(upload_file: UploadFile, filename: str) -> str:
    """Save uploaded file to disk."""
    file_path = UPLOAD_DIR / filename
    async with aiofiles.open(file_path, 'wb') as f:
        content = await upload_file.read()
        await f.write(content)
    return str(file_path)

@app.on_event("startup")
async def startup_event():
    """Initialize the application on startup."""
    success = initialize_processor()
    if not success:
        print("Warning: Resume Processor failed to initialize. Some features may not work.")

@app.get("/")
async def root():
    """Health check endpoint."""
    return {"message": "Resume Similarity API is running", "status": "healthy"}

@app.get("/health")
async def health_check():
    """Detailed health check."""
    return {
        "status": "healthy",
        "processor_initialized": processor is not None,
        "total_users": len(processor.user_embeddings) if processor else 0,
        "timestamp": datetime.now().isoformat()
    }

@app.post("/upload-resume", response_model=UploadResponse)
async def upload_resume(
    file: UploadFile = File(...),
    user_id: str = Form(...),
    email: Optional[str] = Form(None)
):
    """
    Upload and process a resume PDF.
    
    - **file**: PDF file containing the resume
    - **user_id**: Unique identifier for the user
    - **email**: Optional email address of the user
    """
    if not processor:
        raise HTTPException(status_code=503, detail="Resume processor not initialized")
    
    # Validate file type
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")
    
    try:
        # Generate unique filename
        file_extension = Path(file.filename).suffix
        unique_filename = f"{user_id}_{uuid.uuid4().hex[:8]}{file_extension}"
        
        # Save file
        file_path = await save_uploaded_file(file, unique_filename)
        
        # Process the resume
        result = processor.process_resume(user_id, file_path)
        
        if not result:
            raise HTTPException(status_code=400, detail="Failed to process resume")
        
        # Get the actual user_id that was used (might be different if name was extracted)
        actual_user_id = None
        extracted_name = "Unknown"
        
        # Find the user_id that was actually created
        for uid in processor.user_embeddings.keys():
            if uid not in load_users_data():  # This is the newly created one
                actual_user_id = uid
                extracted_name = uid
                break
        
        if not actual_user_id:
            actual_user_id = user_id
            extracted_name = user_id
        
        # Save user metadata
        users_data = load_users_data()
        users_data[actual_user_id] = UserData(
            user_id=actual_user_id,
            name=extracted_name,
            email=email,
            filename=unique_filename,
            upload_date=datetime.now().isoformat(),
            sections=result['resume_data']['sections']
        )
        save_users_data(users_data)
        
        # Save embeddings
        processor.save_embeddings(str(EMBEDDINGS_FILE))
        
        return UploadResponse(
            message="Resume processed successfully",
            user_id=actual_user_id,
            extracted_name=extracted_name,
            success=True
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing resume: {str(e)}")

@app.get("/find-similar/{user_id}", response_model=SimilarityResponse)
async def find_similar_users(user_id: str, limit: int = 5):
    """
    Find users with resumes similar to the specified user.
    
    - **user_id**: The user ID to find similarities for
    - **limit**: Maximum number of similar users to return (default: 5)
    """
    if not processor:
        raise HTTPException(status_code=503, detail="Resume processor not initialized")
    
    if user_id not in processor.user_embeddings:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")
    
    try:
        # Get similar users
        similar_users = processor.find_similar_users(user_id, limit)
        
        # Load user metadata to get names
        users_data = load_users_data()
        
        # Format response
        similar_users_response = []
        for similar_user_id, similarity_score in similar_users:
            user_data = users_data.get(similar_user_id, {})
            similar_users_response.append(SimilarUser(
                user_id=similar_user_id,
                name=user_data.get('name', similar_user_id),
                similarity_score=round(similarity_score, 4)
            ))
        
        return SimilarityResponse(
            query_user=user_id,
            similar_users=similar_users_response
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error finding similar users: {str(e)}")

@app.get("/users", response_model=List[UserData])
async def list_users():
    """Get a list of all users in the system."""
    users_data = load_users_data()
    return list(users_data.values())

@app.get("/users/{user_id}", response_model=UserData)
async def get_user(user_id: str):
    """Get detailed information about a specific user."""
    users_data = load_users_data()
    
    if user_id not in users_data:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")
    
    return users_data[user_id]

@app.delete("/users/{user_id}")
async def delete_user(user_id: str):
    """Delete a user and their resume data."""
    if not processor:
        raise HTTPException(status_code=503, detail="Resume processor not initialized")
    
    # Remove from embeddings
    if user_id in processor.user_embeddings:
        del processor.user_embeddings[user_id]
        processor.save_embeddings(str(EMBEDDINGS_FILE))
    
    # Remove from user metadata
    users_data = load_users_data()
    if user_id in users_data:
        # Also delete the uploaded file
        filename = users_data[user_id].filename
        file_path = UPLOAD_DIR / filename
        if file_path.exists():
            file_path.unlink()
        
        del users_data[user_id]
        save_users_data(users_data)
    
    return {"message": f"User {user_id} deleted successfully"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)