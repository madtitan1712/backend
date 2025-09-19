from fastapi import FastAPI
from users.routes import router as users_router
from events.routes import router as events_router
from admin.routes import router as admin_router
from core.database import init_db
app = FastAPI(title="Alumni App")

@app.on_event("startup")
async def startup_db_client():
    await init_db()

# include routes for different modules
app.include_router(users_router, tags=["Users"])
app.include_router(events_router, tags=["Events"])
app.include_router(admin_router, tags=["Admin"])

@app.get("/")
async def root():
    return {"message": "Welcome to Alumni App"}
