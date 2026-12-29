"""Deal <-> plain dict. Amounts as strings; history as dated stage events."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from .models import Deal, Stage, StageEvent


def deal_to_dict(deal: Deal) -> dict:
    return {
        "id": deal.id, "name": deal.name, "source": deal.source,
        "owner": deal.owner, "amount": str(deal.amount),
        "current_stage": deal.current_stage.value,
        "is_open": deal.is_open,
        "created_on": deal.created_on.isoformat(),
        "history": [{"stage": e.stage.value, "on": e.on.isoformat()}
                    for e in deal.history],
    }


def deal_from_dict(data: dict) -> Deal:
    history = [StageEvent(Stage(e["stage"]), date.fromisoformat(e["on"]))
               for e in data["history"]]
    return Deal(id=str(data["id"]), name=str(data["name"]),
                source=str(data["source"]), amount=Decimal(str(data["amount"])),
                history=history, owner=str(data.get("owner", "")))
