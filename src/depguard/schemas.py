"""
Pydantic models that the LLM's output gets forced into.

These aren't just "nice to have" types -- they're the contract we hand to
Gemini. Instead of asking for prose and hoping to regex it apart later, we
ask the model to fill in exactly this shape, and the SDK validates the
response against it before we ever see it.
"""

from enum import Enum

from pydantic import BaseModel, Field


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class VendorChange(BaseModel):
    vendor: str = Field(description="Name of the vendor/service, e.g. 'Stripe'")
    title: str = Field(description="Short title of the change, e.g. the version or heading")
    effective_date: str = Field(description="Date the change takes/took effect, as written in the source")
    breaking: bool = Field(description="True if this change breaks existing integrations")
    severity: Severity = Field(description="Impact severity if this change is not addressed")
    summary: str = Field(description="1-2 sentence plain-English summary of what changed and why it matters")


class VendorChangeList(BaseModel):
    changes: list[VendorChange]
