from __future__ import annotations
import statistics
from datetime import date
from decimal import Decimal
from .models import FUNNEL, STAGE_PROBABILITY, Deal, Stage

def conversion_rates(deals: list[Deal]) -> list[dict]:
    """Step conversion through the funnel: of the deals that reached stage N,
    how many also reached stage N+1. A deal that closed won counts as having
    converted out of its last open stage, so wins are included in the final
    step by treating WON as reaching the step after NEGOTIATION only when the
    deal actually passed through negotiation. Deals that skip a stage are
    counted where their history says they went; nothing is inferred."""
    rows = []
    for current, nxt in zip(FUNNEL, FUNNEL[1:]):
        reached = [d for d in deals if d.reached(current)]
        converted = [d for d in reached if d.reached(nxt)]
        rows.append({
            "from": current.value, "to": nxt.value,
            "reached": len(reached), "converted": len(converted),
            "rate": (len(converted) / len(reached)) if reached else None,
        })
    return rows

def time_in_stage(deals: list[Deal], as_of: date) -> dict[str, dict]:
    """Days spent in each stage, from stage-entry events. A deal still sitting
    in a stage is measured up to `as_of` (right-censored, and labelled so in
    the README); closed deals contribute their completed stays."""
    samples: dict[str, list[int]] = {s.value: [] for s in FUNNEL}
    for deal in deals:
        for event, following in zip(deal.history, deal.history[1:]):
            if event.stage in FUNNEL:
                samples[event.stage.value].append((following.on - event.on).days)
        last = deal.history[-1]
        if last.stage in FUNNEL:
            samples[last.stage.value].append(max(0, (as_of - last.on).days))
    out = {}
    for stage, days in samples.items():
        out[stage] = {
            "samples": len(days),
            "mean_days": round(statistics.fmean(days), 2) if days else None,
            "median_days": statistics.median(days) if days else None,
        }
    return out

def win_rate_by_source(deals: list[Deal]) -> dict[str, dict]:
    """Won / (won + lost) per source. Open deals are excluded from the rate
    and reported separately, so a source full of fresh deals is not punished."""
    out: dict[str, dict] = {}
    for deal in deals:
        entry = out.setdefault(deal.source,
                               {"won": 0, "lost": 0, "open": 0, "win_rate": None})
        if deal.current_stage == Stage.WON:
            entry["won"] += 1
        elif deal.current_stage == Stage.LOST:
            entry["lost"] += 1
        else:
            entry["open"] += 1
    for entry in out.values():
        closed = entry["won"] + entry["lost"]
        entry["win_rate"] = round(entry["won"] / closed, 4) if closed else None
    return dict(sorted(out.items()))

def pipeline_value(deals: list[Deal]) -> dict:
    open_deals = [d for d in deals if d.is_open]
    by_stage: dict[str, dict] = {}
    for deal in open_deals:
        entry = by_stage.setdefault(deal.current_stage.value,
                                    {"count": 0, "amount": Decimal("0")})
        entry["count"] += 1
        entry["amount"] += deal.amount
    return {
        "open_count": len(open_deals),
        "open_amount": sum((d.amount for d in open_deals), Decimal("0")),
        "by_stage": by_stage,
    }

def forecast(deals: list[Deal], probabilities=None) -> dict:
    """Weighted forecast: open amount x stage close probability, plus won
    revenue already banked. Probabilities are explicit inputs with defaults,
    not learned from the data, and the output says which were used."""
    probs = probabilities or STAGE_PROBABILITY
    weighted = sum((d.amount * probs[d.current_stage] for d in deals if d.is_open),
                   Decimal("0"))
    won = sum((d.amount for d in deals if d.current_stage == Stage.WON), Decimal("0"))
    return {
        "weighted_open": weighted.quantize(Decimal("0.01")),
        "won_amount": won,
        "expected_total": (weighted + won).quantize(Decimal("0.01")),
        "probabilities": {s.value: str(p) for s, p in probs.items()},
    }
