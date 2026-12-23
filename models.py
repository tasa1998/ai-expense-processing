from enum import Enum
from pydantic import BaseModel


class Category(str, Enum):
    MEAL = "meal"
    TRANSPORT = "transport"
    ACCOMMODATION = "accommodation"
    EQUIPMENT = "equipment"
    SOFTWARE = "software"
    SERVICES = "services"
    OTHER = "other"


class Decision(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    MANUAL_REVIEW = "MANUAL_REVIEW"


class LineItem(BaseModel):
    description: str
    category: Category
    amount_eur: float


class DocumentAnalysis(BaseModel):
    vendor: str
    document_number: str | None
    amount_eur: float
    line_items: list[LineItem]

    contains_alcohol: bool | None
    is_personal_expense: bool | None
    has_business_purpose: bool | None

    is_client_meal: bool
    client_name: str | None

    transport_type: str | None
    nights: int | None

    is_credit_note: bool
    is_uncertain: bool
    explanation: str


class ClaimResult(BaseModel):
    id: str
    category: Category
    amount_eur: float
    decision: Decision
    reasoning: str