from typing import Literal
from .schemas import Stage, BasicInfo, Goals, Preferences, UserContext

class StageNames:
    """Constants for stage numbers to avoid magic numbers."""
    ONE: Stage = 1
    TWO: Stage = 2
    THREE: Stage = 3

def validate_payload_for_stage(stage: Stage, payload: dict) -> dict:
    """
    Validates and normalizes the incoming payload for a specific stage,
    returning a plain dict suitable for persistence.
    
    Args:
        stage: The current stage number (1, 2, or 3)
        payload: The raw payload dict to validate
        
    Returns:
        Validated and normalized dict for the stage
        
    Raises:
        ValueError: If stage is invalid
        ValidationError: If payload fails validation
    """
    if stage == 1:
        return BasicInfo.model_validate(payload).model_dump()
    if stage == 2:
        return Goals.model_validate(payload).model_dump()
    if stage == 3:
        return Preferences.model_validate(payload).model_dump()
    raise ValueError("Invalid stage")

def next_stage(cur: Stage) -> Stage | Literal["complete"]:
    """
    Given current stage, returns the next stage number or 'complete' after stage 3.
    
    Args:
        cur: The current stage number
        
    Returns:
        Next stage number (2 or 3) or 'complete' if current stage is 3
    """
    return {1: 2, 2: 3}.get(cur, "complete")

def is_complete(ctx: dict) -> bool:
    """
    True if all three parts of the context are present.
    
    Args:
        ctx: The session context dictionary
        
    Returns:
        True if basic, goals, and prefs are all present
    """
    return all(k in ctx for k in ("basic", "goals", "prefs"))

def merge_context(ctx: dict) -> UserContext:
    """
    Converts the stored partial context dict to a validated UserContext.
    
    Args:
        ctx: Dictionary containing basic, goals, and prefs
        
    Returns:
        Validated UserContext model
        
    Raises:
        ValidationError: If context is incomplete or invalid
    """
    return UserContext.model_validate({
        "basic": ctx["basic"],
        "goals": ctx["goals"],
        "prefs": ctx["prefs"],
    })
