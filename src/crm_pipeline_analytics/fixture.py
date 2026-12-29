from __future__ import annotations
import random
from datetime import date, timedelta
from decimal import Decimal
from .models import FUNNEL, Deal, Stage, StageEvent

SOURCES = ["referral", "website", "outreach", "partner"]

def generate_sample_deals(count: int = 120, seed: int = 42,
                          start: date = date(2025, 9, 1)) -> list[Deal]:
    """Deterministic SAMPLE data for the demo and tests. These are generated
    fixture deals, not real customers, revenue, or results. The same seed
    always produces the same dataset, so demo numbers are reproducible."""
    rng = random.Random(seed)
    deals = []
    for i in range(count):
        source = rng.choice(SOURCES)
        amount = Decimal(rng.randrange(500, 12001, 250))
        created = start + timedelta(days=rng.randrange(0, 90))
        history = [StageEvent(Stage.NEW, created)]
        cursor = created
        # Walk the funnel; each step either advances, stalls open, or is lost.
        for stage in FUNNEL[1:]:
            roll = rng.random()
            if roll < 0.18:
                cursor += timedelta(days=rng.randrange(1, 21))
                history.append(StageEvent(Stage.LOST, cursor))
                break
            if roll < 0.38:
                break  # still open in the current stage
            cursor += timedelta(days=rng.randrange(1, 21))
            history.append(StageEvent(stage, cursor))
        else:
            # Reached negotiation: close it out one way or the other.
            cursor += timedelta(days=rng.randrange(1, 21))
            history.append(StageEvent(Stage.WON if rng.random() < 0.6 else Stage.LOST, cursor))
        deals.append(Deal(id=f"sample-{i + 1:03d}", name=f"Sample deal {i + 1}",
                          source=source, amount=amount, history=history,
                          owner=f"sample-owner-{chr(ord('a') + i % 3)}"))
    return deals
