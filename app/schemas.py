from pydantic import BaseModel, Field, field_validator
from typing import List, Dict, Optional


# --- WEB API INPUT/OUTPUT SCHEMAS ---
class UserRequest(BaseModel):
    message: str
    user_id: str


class AssistantResponse(BaseModel):
    reply: str


class ChatMessage(BaseModel):
    role: str
    content: str


class FeedbackRequest(BaseModel):
    user_id: str
    thumbs_up: Optional[bool] = None
    star_rating: Optional[int] = None
    free_text: Optional[str] = None


class FeedbackResponse(BaseModel):
    message: str


class ExtractedAdmissionData(BaseModel):
    jamb_score: Optional[int] = Field(
        default=None,
        description="Total UTME/JAMB score (0-400). Null if missing."
    )
    jamb_subjects: List[str] = Field(
        default_factory=list,
        description="Normalized 3-letter JAMB subject codes. Empty list if not mentioned."
    )
    sittings: List[Dict[str, str]] = Field(
        default_factory=list,
        description=(
            "List of O'Level exam sittings. Each sitting is a flat dictionary "
            "where keys are 3-letter subject codes and values are grades. "
            "Example: [{{'eng': 'A1', 'mat': 'B2', 'phy': 'B3'}}]. "
            "NEVER nest subjects inside another key. Max 2 sittings."
        )
    )
    requested_course: Optional[str] = Field(
        default=None,
        description=(
            "The specific course the user is asking about, if any. "
            "Null if not mentioned."
        )
    )

    @field_validator("jamb_subjects", mode="before")
    @classmethod
    def coerce_jamb_subjects(cls, v):
        if v is None:
            return []
        if isinstance(v, list):
            return [str(s).lower().strip() for s in v if s]
        return []

    @field_validator("sittings", mode="before")
    @classmethod
    def flatten_sittings(cls, v):
        if v is None:
            return []
        cleaned = []
        for sitting in v:
            if isinstance(sitting, dict):
                if "subjects" in sitting and isinstance(sitting["subjects"], dict):
                    cleaned.append(sitting["subjects"])
                else:
                    flat = {
                        k.lower().strip(): val.upper().strip()
                        for k, val in sitting.items()
                        if isinstance(val, str)
                    }
                    if flat:
                        cleaned.append(flat)
        return cleaned