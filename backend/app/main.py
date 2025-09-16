from typing import Optional
from fastapi import FastAPI, HTTPException, APIRouter
from pydantic import BaseModel, EmailStr, AnyUrl

from .config import get_settings
from .db import (
    get_mongo_client, get_db, init_indexes, create_session,
    upsert_user, get_user_by_email, upsert_exercise, get_exercise_by_name,
    get_session, update_session_context, set_current_stage
)
from .orchestrator import (
    validate_payload_for_stage, next_stage, is_complete, merge_context
)

settings = get_settings()
app = FastAPI(title=settings.APP_NAME)

# Request models
class UserCreate(BaseModel):
    email: EmailStr
    profile: dict = {}

class ExerciseCreate(BaseModel):
    name: str
    url: Optional[AnyUrl] = None
    aliases: list[str] = []
    muscle_groups: list[str] = []
    equipment: list[str] = []

@app.on_event("startup")
async def startup_event():
    """Initialize application and database connection."""
    client = get_mongo_client()
    db_status = "not configured"
    
    if client is not None:
        db = get_db()
        if db is not None:
            try:
                init_indexes(db)
                db_status = "ok"
            except Exception as e:
                print(f"Failed to initialize DB indexes: {e}")
                db_status = "error"
    
    print(f"Starting {settings.APP_NAME} in {settings.ENV} environment (DB: {db_status})")

@app.on_event("shutdown")
async def shutdown_event():
    """Clean up database connection."""
    client = get_mongo_client()
    if client:
        client.close()

@app.get("/")
async def root():
    """Root endpoint returning application information."""
    return {"message": "AI Fitness Assistant API"}

def check_db_status() -> str:
    """Check database connection status."""
    db = get_db()
    if db is None:
        return "not_configured"
    try:
        db.command("ping")
        return "ok"
    except Exception:
        return "down"

@app.get("/health")
async def health():
    """Health check endpoint returning application status."""
    return {
        "ok": True,
        "app": settings.APP_NAME,
        "env": settings.ENV,
        "provider": settings.LLM_PROVIDER,
        "db_status": check_db_status(),
        "version": "v0"
    }

def ensure_db_available():
    """Verify database is configured and available."""
    status = check_db_status()
    if status == "not_configured":
        raise HTTPException(status_code=503, detail="Database not configured")
    if status == "down":
        raise HTTPException(status_code=503, detail="Database unavailable")

@app.post("/admin/users/upsert")
async def admin_upsert_user(user: UserCreate):
    """Create or update a user document."""
    ensure_db_available()
    user_id = upsert_user(user.email, user.profile)
    return {"id": user_id}

@app.get("/admin/users/{email}")
async def admin_get_user(email: str):
    """Retrieve a user document by email."""
    ensure_db_available()
    user = get_user_by_email(email)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"id": user["email"], "profile": user.get("profile", {})}

@app.post("/admin/exercises/upsert")
async def admin_upsert_exercise(exercise: ExerciseCreate):
    """Create or update an exercise document."""
    ensure_db_available()
    exercise_id = upsert_exercise(exercise.name, exercise.model_dump(exclude_unset=True))
    return {"id": exercise_id}

@app.get("/admin/exercises/{name}")
async def admin_get_exercise(name: str):
    """Retrieve an exercise document by name or alias."""
    ensure_db_available()
    exercise = get_exercise_by_name(name)
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")
    return exercise

# Session management routes
router = APIRouter()

@router.post("/session/start")
async def start_session(user_id: str | None = None):
    """
    Start a new 3-stage intake session.
    Returns a session_id and current_stage=1.
    """
    db = get_db()
    if db is None:
        raise HTTPException(status_code=503, detail="Database not configured")
    sid = create_session(db, user_id=user_id)
    return {"session_id": sid, "current_stage": 1}

@router.post("/chat")
async def submit_stage(body: dict):
    """
    Submit payload for the CURRENT stage of a session.
    
    Body:
      {
        "session_id": "<uuid>",
        "stage": 1 | 2 | 3,
        "payload": { ...stage-specific fields... }
      }
      
    Returns:
        For stages 1-2: { "status": "ok", "next_stage": next_stage_number }
        For stage 3: { "status": "complete", "context": merged_user_context }
    """
    db = get_db()
    if db is None:
        raise HTTPException(status_code=503, detail="Database not configured")

    session_id = body.get("session_id")
    stage = body.get("stage")
    payload = body.get("payload") or {}

    if not session_id or stage not in (1, 2, 3):
        raise HTTPException(status_code=400, detail="Missing or invalid session_id/stage")

    sess = get_session(db, session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")

    if sess.get("current_stage") != stage:
        raise HTTPException(
            status_code=409,
            detail=f"Out-of-order stage. Expected stage {sess.get('current_stage')}, got {stage}"
        )

    # Validate stage payload
    try:
        valid = validate_payload_for_stage(stage, payload)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    key_map = {1: "basic", 2: "goals", 3: "prefs"}
    key = key_map[stage]

    updated = update_session_context(db, session_id, key=key, value=valid)
    if not updated:
        raise HTTPException(status_code=500, detail="Failed to update session")

    ctx = updated.get("context", {})
    nxt = next_stage(stage)

    if nxt == "complete" or is_complete(ctx):
        # Lock stage to 3 and return the merged UserContext
        set_current_stage(db, session_id, 3)
        try:
            merged = merge_context(ctx)
            return {
                "status": "complete",
                "session_id": session_id,
                "context": merged.model_dump()
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to merge context: {str(e)}")

    # Advance stage
    set_current_stage(db, session_id, int(nxt))
    return {"status": "ok", "session_id": session_id, "next_stage": nxt}

@router.get("/session/{session_id}")
async def get_session_state(session_id: str):
    """Returns the raw session document (without _id) for inspection/debugging."""
    db = get_db()
    if db is None:
        raise HTTPException(status_code=503, detail="Database not configured")
    sess = get_session(db, session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"session": sess}

# Include the session router
app.include_router(router)
