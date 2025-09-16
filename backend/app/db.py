import string
import uuid
from datetime import datetime, timezone
from typing import Optional
from functools import lru_cache

from pymongo import MongoClient, ASCENDING
from pymongo.database import Database
from pymongo.collection import Collection

from .config import get_settings

@lru_cache()
def get_mongo_client() -> Optional[MongoClient]:
    """Get a cached MongoDB client instance if MONGODB_URI is configured."""
    settings = get_settings()
    if not settings.MONGODB_URI:
        return None
    return MongoClient(
        settings.MONGODB_URI,
        ssl=True,
        tlsAllowInvalidCertificates=settings.ENV == "local" 
    )

def get_db() -> Optional[Database]:
    """Get the MongoDB database instance if available."""
    client = get_mongo_client()
    if client is None:
        return None
    return client[get_settings().DB_NAME]

def init_indexes(db: Database) -> None:
    """Initialize collections and indexes."""
    # Users collection
    users: Collection = db.users
    users.create_index("email", unique=True)

    # Exercises collection
    exercises: Collection = db.exercises
    exercises.create_index("name_normalized", unique=True)
    exercises.create_index("aliases")
    
    # Sessions collection
    sessions: Collection = db.sessions
    sessions.create_index("session_id", unique=True)
    sessions.create_index("user_id")
    sessions.create_index("updated_at")

def normalize_name(s: str) -> str:
    """Convert string to normalized form for consistent matching."""
    # Remove punctuation and convert to lowercase
    translator = str.maketrans("", "", string.punctuation)
    normalized = s.translate(translator).lower()
    # Replace spaces with underscores and remove consecutive underscores
    return "_".join(filter(None, normalized.split()))

def upsert_user(email: str, profile: dict) -> str:
    """Create or update a user document."""
    db = get_db()
    if db is None:
        raise RuntimeError("Database not configured")
    
    now = datetime.utcnow()
    update = {
        "$set": {
            "email": email,
            "profile": profile,
            "updated_at": now
        },
        "$setOnInsert": {
            "created_at": now
        }
    }
    
    result = db.users.update_one(
        {"email": email},
        update,
        upsert=True
    )
    
    if result.upserted_id:
        return str(result.upserted_id)
    
    doc = db.users.find_one({"email": email})
    return str(doc["email"])

def get_user_by_email(email: str) -> Optional[dict]:
    """Retrieve a user document by email."""
    db = get_db()
    if db is None:
        raise RuntimeError("Database not configured")
    return db.users.find_one({"email": email})

def upsert_exercise(name: str, data: dict) -> str:
    """Create or update an exercise document."""
    db = get_db()
    if db is None:
        raise RuntimeError("Database not configured")
    
    name_normalized = normalize_name(name)
    aliases = [normalize_name(alias) for alias in data.get("aliases", [])]
    if name_normalized not in aliases:
        aliases.append(name_normalized)
    
    now = datetime.utcnow()
    update = {
        "$set": {
            "name": name,
            "name_normalized": name_normalized,
            "aliases": aliases,
            "url": data.get("url"),
            "muscle_groups": data.get("muscle_groups", []),
            "equipment": data.get("equipment", []),
            "updated_at": now
        },
        "$setOnInsert": {
            "created_at": now
        }
    }
    
    result = db.exercises.update_one(
        {"name_normalized": name_normalized},
        update,
        upsert=True
    )
    
    if result.upserted_id:
        return str(result.upserted_id)
    
    doc = db.exercises.find_one({"name_normalized": name_normalized})
    return str(doc["_id"])

def get_exercise_by_name(name: str) -> Optional[dict]:
    """Retrieve an exercise document by name or alias."""
    db = get_db()
    if db is None:
        raise RuntimeError("Database not configured")
    
    name_normalized = normalize_name(name)
    return db.exercises.find_one({
        "$or": [
            {"name_normalized": name_normalized},
            {"aliases": name_normalized}
        ]
    })

def _now_iso() -> str:
    """Return current UTC time in ISO format."""
    return datetime.now(timezone.utc).isoformat()

def create_session(db: Database, user_id: str | None = None) -> str:
    """
    Create a new session at stage=1 with empty context.
    Returns the generated session_id.
    """
    if db is None:
        raise RuntimeError("Database not configured")
    
    sid = str(uuid.uuid4())
    db.sessions.insert_one({
        "session_id": sid,
        "user_id": user_id,
        "current_stage": 1,
        "context": {},              # will hold 'basic'|'goals'|'prefs' later
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
    })
    return sid

def get_session(db: Database, session_id: str) -> dict | None:
    """
    Returns the session doc without _id, or None.
    
    Args:
        db: MongoDB database instance
        session_id: The unique session identifier
        
    Returns:
        Session document without _id field, or None if not found
        
    Raises:
        RuntimeError: If database is not configured
    """
    if db is None:
        raise RuntimeError("Database not configured")
    return db.sessions.find_one({"session_id": session_id}, {"_id": 0})

def update_session_context(db: Database, session_id: str, key: str, value: dict) -> dict | None:
    """
    Upserts the sub-document for the given key ('basic'|'goals'|'prefs') and updates updated_at.
    
    Args:
        db: MongoDB database instance
        session_id: The unique session identifier
        key: Context key to update ('basic', 'goals', or 'prefs')
        value: Validated dict to store for the key
        
    Returns:
        Updated session document without _id, or None if not found
        
    Raises:
        RuntimeError: If database is not configured
    """
    if db is None:
        raise RuntimeError("Database not configured")
    return db.sessions.find_one_and_update(
        {"session_id": session_id},
        {"$set": {f"context.{key}": value, "updated_at": _now_iso()}},
        return_document=True,
        projection={"_id": 0},
    )

def set_current_stage(db: Database, session_id: str, stage: int) -> None:
    """
    Sets the current stage and updates updated_at.
    
    Args:
        db: MongoDB database instance
        session_id: The unique session identifier
        stage: The new stage number to set
        
    Raises:
        RuntimeError: If database is not configured
    """
    if db is None:
        raise RuntimeError("Database not configured")
    db.sessions.update_one(
        {"session_id": session_id},
        {"$set": {"current_stage": stage, "updated_at": _now_iso()}}
    )
