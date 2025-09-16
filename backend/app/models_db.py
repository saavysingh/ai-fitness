from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, AnyUrl

class UserDoc(BaseModel):
    """Database model for user documents."""
    email: EmailStr
    profile: dict = {}
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class ExerciseDoc(BaseModel):
    """Database model for exercise documents."""
    name: str                      # canonical display name, e.g., "Push-Up"
    name_normalized: str           # "push_up"
    aliases: list[str] = []        # normalized list
    url: Optional[AnyUrl] = None   # tutorial link
    muscle_groups: list[str] = []  # e.g., ["chest","triceps","core"]
    equipment: list[str] = []      # e.g., ["bodyweight","dumbbell"]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
