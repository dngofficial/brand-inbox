"""Internal contract; map external inputs into these types at the boundary."""
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

Category = Literal["paid_opportunity", "gifting", "negotiation", "follow_up", "decline", "needs_review", "spam"]
CATEGORIES = ("paid_opportunity", "gifting", "negotiation", "follow_up", "decline", "needs_review", "spam")
PRIORITIES = ("high", "normal", "low")


@dataclass(frozen=True)
class Creator:
    name: str
    niche: str
    voice: str
    preferences: tuple[str, ...] = ()
    restrictions: tuple[str, ...] = ()
    id: str = "default"
    example_replies: tuple[str, ...] = ()


@dataclass(frozen=True)
class Message:
    sender: str
    role: Literal["brand", "creator"]
    body: str
    sent_at: date
    id: str = "m1"


@dataclass(frozen=True)
class Thread:
    id: str
    brand: str
    subject: str
    messages: tuple[Message, ...]
    creator_id: str = "default"

    as_of: date | None = None

    @property
    def latest(self) -> Message:
        return self.messages[-1]


TERMS = ("budget", "deliverables", "timeline", "usage_rights", "exclusivity")
STATES = ("open", "waiting", "stalled", "closed", "unsafe", "uncertain", "conflict")


@dataclass(frozen=True)
class Result:
    thread_id: str
    category: Category
    priority: Literal["high", "normal", "low"]
    summary: str
    next_action: str
    missing_info: tuple[str, ...]
    evidence: tuple[str, ...]
    needs_review: bool
    draft_subject: str
    draft_body: str
    provider: str
    deal_terms: dict[str, str | None] = field(default_factory=dict)
    confidence: float | None = None

    state: str = "open"
    term_sources: dict[str, str | None] = field(default_factory=dict)

    def __post_init__(self):
        if self.state not in STATES or type(self.needs_review) is not bool:
            raise ValueError("Invalid review state")
        if set(self.deal_terms) != set(TERMS) or set(self.term_sources) != set(TERMS):
            raise ValueError("Incomplete deal terms")
        if bool(self.draft_subject) != bool(self.draft_body):
            raise ValueError("Incomplete draft")
        if self.category not in CATEGORIES or self.priority not in PRIORITIES:
            raise ValueError("Invalid result label")
        if not self.thread_id or not self.summary or not self.next_action:
            raise ValueError("Required result fields missing")
        if self.confidence is not None and (not isinstance(self.confidence, (int, float)) or isinstance(self.confidence, bool) or not 0 <= self.confidence <= 1):
            raise ValueError("Confidence must be between 0 and 1, or null")
