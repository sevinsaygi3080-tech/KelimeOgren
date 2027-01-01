"""Kelime Öğren - küçük karar kayıt şeması (MVP)."""

from dataclasses import dataclass, asdict
from datetime import datetime, timezone


@dataclass
class DecisionRecord:
    entity: str
    before_state: str
    event: str
    after_state: str
    status: str  # yes/no/unknown
    reason_code: str = ""
    reason_note: str = ""
    evidence: str = ""
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict:
        return asdict(self)


def make_decision_record(entity, before_state, event, after_state, status, reason_code="", reason_note="", evidence="") -> DecisionRecord:
    return DecisionRecord(
        entity=entity,
        before_state=before_state,
        event=event,
        after_state=after_state,
        status=status,
        reason_code=reason_code,
        reason_note=reason_note,
        evidence=evidence,
    )
