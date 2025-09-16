from typing import Literal
from pydantic import BaseModel, Field, conint

Stage = Literal[1, 2, 3]

class BasicInfo(BaseModel):
    """Stage 1: Basic body & experience info used to scale intensity/volume."""
    age: int = Field(ge=10, le=100)
    sex: Literal["female", "male", "other"]
    height_cm: int = Field(ge=120, le=230)
    weight_kg: int = Field(ge=30, le=220)
    experience: Literal["beginner", "intermediate", "advanced"]

class Goals(BaseModel):
    """Stage 2: Desired outcome and weekly commitment."""
    primary: Literal["fat_loss", "muscle_gain", "strength", "mobility", "general_fitness"]
    days_per_week: int = Field(ge=2, le=7)
    session_length_min: int = Field(ge=20, le=120)
    target_areas: list[str] = []

class Preferences(BaseModel):
    """Stage 3: Equipment, injuries, dislikes, environment."""
    equipment: list[str] = []
    injuries: list[str] = []
    dislikes: list[str] = []
    environment: Literal["home", "gym"] = "home"

class UserContext(BaseModel):
    """Complete context assembled after all 3 stages."""
    basic: BasicInfo
    goals: Goals
    prefs: Preferences
