from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum

class Stage(Enum):
    NEW = "new"
    CONTACTED = "contacted"
    QUALIFIED = "qualified"
    PROPOSAL = "proposal"
    NEGOTIATION = "negotiation"
    WON = "won"
    LOST = "lost"

# Funnel order. WON/LOST are terminal outcomes, not funnel steps.
FUNNEL = [Stage.NEW, Stage.CONTACTED, Stage.QUALIFIED, Stage.PROPOSAL, Stage.NEGOTIATION]
TERMINAL = {Stage.WON, Stage.LOST}

# Default close probability per open stage, used by the weighted forecast.
STAGE_PROBABILITY = {
    Stage.NEW: Decimal("0.05"),
    Stage.CONTACTED: Decimal("0.10"),
    Stage.QUALIFIED: Decimal("0.25"),
    Stage.PROPOSAL: Decimal("0.50"),
    Stage.NEGOTIATION: Decimal("0.75"),
    Stage.WON: Decimal("1"),
    Stage.LOST: Decimal("0"),
}

@dataclass(frozen=True)
class StageEvent:
    stage: Stage
    on: date

@dataclass
class Deal:
    id: str
    name: str
    source: str
    amount: Decimal
    history: list[StageEvent] = field(default_factory=list)
    owner: str = ""

    def __post_init__(self):
        self.amount = Decimal(str(self.amount))
        if not str(self.id).strip() or not str(self.name).strip() \
                or not str(self.source).strip():
            raise ValueError("deal id, name, and source are required")
        if self.amount < 0:
            raise ValueError("amount cannot be negative")
        if not self.history:
            raise ValueError("a deal needs at least its creation stage event")
        dates = [e.on for e in self.history]
        if dates != sorted(dates):
            raise ValueError("stage history must be in chronological order")
        for event in self.history[:-1]:
            if event.stage in TERMINAL:
                raise ValueError("no stage events after a terminal stage")

    @property
    def current_stage(self) -> Stage:
        return self.history[-1].stage

    @property
    def is_open(self) -> bool:
        return self.current_stage not in TERMINAL

    @property
    def created_on(self) -> date:
        return self.history[0].on

    def reached(self, stage: Stage) -> bool:
        return any(e.stage == stage for e in self.history)

    def advance(self, stage: Stage, on: date) -> None:
        if not self.is_open:
            raise ValueError("a closed deal cannot change stage")
        if on < self.history[-1].on:
            raise ValueError("stage event date cannot go backwards")
        if stage == self.current_stage:
            raise ValueError(f"deal is already in stage {stage.value}")
        self.history.append(StageEvent(stage, on))

    @property
    def last_event_on(self) -> date:
        return self.history[-1].on

    def days_in_current_stage(self, as_of: date) -> int:
        return max(0, (as_of - self.last_event_on).days)

    def age_days(self, as_of: date) -> int:
        return max(0, (as_of - self.created_on).days)

    @property
    def closed_on(self) -> date | None:
        return self.last_event_on if not self.is_open else None
