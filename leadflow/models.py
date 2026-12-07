"""Domain schemas shared by every stage of the pipeline."""
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class Source(str, Enum):
    INSTAGRAM = "instagram"
    WEBSITE = "website"


class Channel(str, Enum):
    IG_DM = "ig_dm"
    IG_COMMENT = "ig_comment"
    IG_LEAD_FORM = "ig_lead_form"
    WEB_FORM = "web_form"


class LeadStatus(str, Enum):
    NEW = "new"
    QUALIFYING = "qualifying"
    AWAITING_REPLY = "awaiting_reply"
    SCORED = "scored"
    FOLLOW_UP_SENT = "follow_up_sent"
    NURTURE = "nurture"
    HANDED_OVER = "handed_over"
    CLOSED = "closed"
    OPTED_OUT = "opted_out"


class Band(str, Enum):
    HOT = "hot"
    WARM = "warm"
    COLD = "cold"


class Route(str, Enum):
    BOOK_MEETING = "book_meeting"
    WARM_FOLLOW_UP = "warm_follow_up"
    NURTURE = "nurture"
    PARK = "park"
    CLARIFY = "clarify"
    HUMAN_REVIEW = "human_review"
    HUMAN_SENSITIVE = "human_sensitive"
    OPT_OUT = "opt_out"
    NO_ACTION = "no_action"


class ServiceCategory(str, Enum):
    WEBSITE = "website"
    MOBILE_APP = "mobile_app"
    DIGITAL_MARKETING = "digital_marketing"
    AI_AUTOMATION = "ai_automation"
    CLOUD_DEVOPS = "cloud_devops"
    CUSTOM_SOFTWARE = "custom_software"
    OTHER = "other"
    NONE = "none"


IN_SCOPE_SERVICES = frozenset(
    {
        ServiceCategory.WEBSITE,
        ServiceCategory.MOBILE_APP,
        ServiceCategory.DIGITAL_MARKETING,
        ServiceCategory.AI_AUTOMATION,
        ServiceCategory.CLOUD_DEVOPS,
        ServiceCategory.CUSTOM_SOFTWARE,
    }
)


class Intent(str, Enum):
    PURCHASE = "purchase"
    EXPLORING = "exploring"
    STUDENT_OR_JOB = "student_or_job"
    SPAM = "spam"
    SUPPORT = "support"
    UNCLEAR = "unclear"


class Contact(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    ig_handle: Optional[str] = None
    ig_user_id: Optional[str] = None

    def is_reachable(self) -> bool:
        return bool(self.email or self.phone or self.ig_user_id or self.ig_handle)


class NormalizedLead(BaseModel):
    """Single schema every inbound source is mapped to before any AI runs."""

    source: Source
    channel: Channel
    idempotency_key: str
    external_id: str
    contact: Contact
    message: str = ""
    company: Optional[str] = None
    form_fields: Dict[str, str] = Field(default_factory=dict)
    received_at: str


class Extraction(BaseModel):
    """Structured qualification data. Produced by an extractor, validated here."""

    need: Optional[str] = Field(None, max_length=200)
    service_category: ServiceCategory = ServiceCategory.NONE
    budget_inr: Optional[int] = Field(None, ge=0)
    budget_text: Optional[str] = Field(None, max_length=120)
    timeline_days: Optional[int] = Field(None, ge=0)
    timeline_text: Optional[str] = Field(None, max_length=120)
    is_decision_maker: Optional[bool] = None
    role_text: Optional[str] = Field(None, max_length=120)
    company: Optional[str] = Field(None, max_length=120)
    location: Optional[str] = Field(None, max_length=120)
    intent: Intent = Intent.UNCLEAR
    language: str = "en"


class ExtractionResult(BaseModel):
    extraction: Extraction
    extractor: str
    model: Optional[str] = None
    prompt_version: Optional[str] = None
    attempts: int = 1
    used_fallback: bool = False
    dropped_fields: List[str] = Field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    raw_output: Optional[str] = None


class PrescreenResult(BaseModel):
    opt_out: bool = False
    sensitive: bool = False
    sensitive_reasons: List[str] = Field(default_factory=list)
    injection_suspected: bool = False
    injection_markers: List[str] = Field(default_factory=list)


class ScoreResult(BaseModel):
    band: Band
    points: int
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str
    signals: Dict[str, int]
    missing_fields: List[str] = Field(default_factory=list)
    disqualified: bool = False
    near_hot: bool = False


class Decision(BaseModel):
    route: Route
    target_status: LeadStatus
    template: Optional[str] = None
    owner: Optional[str] = None
    reason: str
