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


def stale_deals(deals: list[Deal], as_of: date, stale_days: int = 14) -> list[dict]:
    """Open deals with no stage movement for at least `stale_days`, oldest
    first. This is the follow-up list a pipeline review actually needs."""
    rows = [{"id": d.id, "name": d.name, "source": d.source, "owner": d.owner,
             "stage": d.current_stage.value, "amount": d.amount,
             "days_in_stage": d.days_in_current_stage(as_of),
             "last_event_on": d.last_event_on.isoformat()}
            for d in deals if d.is_open
            and d.days_in_current_stage(as_of) >= stale_days]
    return sorted(rows, key=lambda r: -r["days_in_stage"])


def stage_aging(deals: list[Deal], as_of: date) -> dict[str, dict]:
    """Open deals bucketed by days in current stage, per stage."""
    buckets = ("0-7", "8-14", "15-30", "31+")
    def bucket(days):
        return "0-7" if days <= 7 else "8-14" if days <= 14 else \
            "15-30" if days <= 30 else "31+"
    out = {s.value: {b: 0 for b in buckets} for s in FUNNEL}
    for deal in deals:
        if deal.is_open:
            out[deal.current_stage.value][
                bucket(deal.days_in_current_stage(as_of))] += 1
    return out


def cohort_by_month(deals: list[Deal]) -> list[dict]:
    """Deals grouped by creation month: volume, win rate once closed, and
    won amount. Young cohorts have mostly-open deals, so win_rate is None
    until at least one deal closes."""
    cohorts: dict[str, dict] = {}
    for deal in deals:
        key = deal.created_on.strftime("%Y-%m")
        entry = cohorts.setdefault(key, {"month": key, "created": 0, "won": 0,
                                         "lost": 0, "open": 0,
                                         "won_amount": Decimal("0")})
        entry["created"] += 1
        if deal.current_stage == Stage.WON:
            entry["won"] += 1
            entry["won_amount"] += deal.amount
        elif deal.current_stage == Stage.LOST:
            entry["lost"] += 1
        else:
            entry["open"] += 1
    for entry in cohorts.values():
        closed = entry["won"] + entry["lost"]
        entry["win_rate"] = round(entry["won"] / closed, 4) if closed else None
    return [cohorts[k] for k in sorted(cohorts)]


def won_by_month(deals: list[Deal]) -> list[dict]:
    """Won count and amount by the month the deal closed."""
    months: dict[str, dict] = {}
    for deal in deals:
        if deal.current_stage == Stage.WON and deal.closed_on:
            key = deal.closed_on.strftime("%Y-%m")
            entry = months.setdefault(key, {"month": key, "won": 0,
                                            "amount": Decimal("0")})
            entry["won"] += 1
            entry["amount"] += deal.amount
    return [months[k] for k in sorted(months)]


def cycle_time(deals: list[Deal]) -> dict:
    """Days from creation to close, won vs lost. None when nothing closed."""
    def stats(stage):
        days = [(d.closed_on - d.created_on).days for d in deals
                if d.current_stage == stage and d.closed_on]
        return {"count": len(days),
                "mean_days": round(statistics.fmean(days), 2) if days else None,
                "median_days": statistics.median(days) if days else None}
    return {"won": stats(Stage.WON), "lost": stats(Stage.LOST)}


def forecast_scenarios(deals: list[Deal]) -> dict:
    """Conservative/base/optimistic weighted forecast by scaling the stage
    probabilities (x0.5 / x1 / x1.5, capped at 1). The multipliers are
    explicit assumptions, not learned parameters."""
    scenarios = {}
    for name, factor in (("conservative", Decimal("0.5")),
                         ("base", Decimal("1")),
                         ("optimistic", Decimal("1.5"))):
        probs = {stage: min(Decimal("1"), p * factor)
                 for stage, p in STAGE_PROBABILITY.items()}
        scenarios[name] = forecast(deals, probs)
    return scenarios


def owner_summary(deals: list[Deal], as_of: date, stale_days: int = 14) -> dict:
    """Per-owner open pipeline, stale count, and closed record."""
    out: dict[str, dict] = {}
    for deal in deals:
        owner = deal.owner or "(unassigned)"
        entry = out.setdefault(owner, {"open": 0, "open_amount": Decimal("0"),
                                       "stale": 0, "won": 0, "lost": 0})
        if deal.is_open:
            entry["open"] += 1
            entry["open_amount"] += deal.amount
            if deal.days_in_current_stage(as_of) >= stale_days:
                entry["stale"] += 1
        elif deal.current_stage == Stage.WON:
            entry["won"] += 1
        else:
            entry["lost"] += 1
    return dict(sorted(out.items()))
