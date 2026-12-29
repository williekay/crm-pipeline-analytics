"""Service layer: deal CRUD + advance, import/export, dashboard analytics,
synthetic seed."""
from __future__ import annotations

import csv
import io
import json
from datetime import date
from decimal import Decimal, InvalidOperation

from . import analytics
from .config import Config
from .errors import ConflictError, NotFoundError, ValidationError
from .fixture import generate_sample_deals
from .logging_conf import get_logger
from .models import Deal, Stage, StageEvent
from .serialization import deal_from_dict, deal_to_dict
from .storage import DealRepository


def _date(value, field="date"):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise ValidationError(f"{field} must be an ISO date (YYYY-MM-DD)") from exc


def _jsonable(payload):
    return json.loads(json.dumps(payload, default=str))


class PipelineService:
    def __init__(self, config=None, repository=None):
        self.config = config or Config()
        self.log = get_logger(level=self.config.log_level)
        self.repository = repository
        self._memory = {}

    @classmethod
    def from_config(cls, config):
        return cls(config, repository=DealRepository(config.db_path))

    def _save(self, deal):
        if self.repository is not None:
            return self.repository.save(deal)
        created = deal.id not in self._memory
        self._memory[deal.id] = deal
        return created

    def _get(self, deal_id):
        deal = self.repository.get(deal_id) if self.repository else \
            self._memory.get(deal_id)
        if deal is None:
            raise NotFoundError(f"unknown deal: {deal_id}")
        return deal

    def _all(self):
        if self.repository is not None:
            return self.repository.all()
        return [self._memory[k] for k in sorted(self._memory)]

    def create(self, data):
        if not isinstance(data, dict):
            raise ValidationError("deal body must be an object")
        try:
            if data.get("history"):
                deal = deal_from_dict(data)
            else:
                created_on = _date(data.get("created_on") or date.today(),
                                   "created_on")
                deal = Deal(id=str(data.get("id", "")), name=str(data.get("name", "")),
                            source=str(data.get("source", "")),
                            amount=Decimal(str(data.get("amount", "0"))),
                            history=[StageEvent(Stage.NEW, created_on)],
                            owner=str(data.get("owner", "")))
        except ValidationError:
            raise
        except (ValueError, KeyError, InvalidOperation) as exc:
            raise ValidationError(str(exc)) from exc
        try:
            self._get(deal.id)
            raise ConflictError(f"deal {deal.id} already exists")
        except NotFoundError:
            pass
        self._save(deal)
        return deal_to_dict(deal)

    def get(self, deal_id):
        return deal_to_dict(self._get(deal_id))

    def list(self, limit=50, offset=0, stage=None, source=None, owner=None):
        if stage is not None and stage not in {s.value for s in Stage}:
            raise ValidationError(f"unknown stage: {stage}")
        if self.repository is not None:
            page = self.repository.list(limit, offset, stage, source, owner)
            page["items"] = [deal_to_dict(d) for d in page["items"]]
            return page
        rows = [d for d in self._all()
                if (stage is None or d.current_stage.value == stage)
                and (source is None or d.source == source)
                and (owner is None or d.owner == owner)]
        return {"items": [deal_to_dict(d) for d in rows[offset:offset + limit]],
                "total": len(rows), "limit": limit, "offset": offset}

    def advance(self, deal_id, stage, on=None):
        deal = self._get(deal_id)
        try:
            target = Stage(str(stage))
        except ValueError as exc:
            raise ValidationError(f"unknown stage: {stage}") from exc
        try:
            deal.advance(target, _date(on or date.today(), "on"))
        except ValueError as exc:
            raise ConflictError(str(exc)) from exc
        self._save(deal)
        self.log.info("deal advanced", extra={"deal_id": deal_id,
                                              "stage": target.value})
        return deal_to_dict(deal)

    def delete(self, deal_id):
        self._get(deal_id)
        if self.repository is not None:
            self.repository.delete(deal_id)
        else:
            del self._memory[deal_id]
        return {"id": deal_id, "deleted": True}

    def import_deals(self, rows):
        if not isinstance(rows, list) or not rows:
            raise ValidationError("deals must be a non-empty list")
        created, errors = [], []
        for i, row in enumerate(rows):
            try:
                created.append(self.create(row)["id"])
            except (ValidationError, ConflictError) as exc:
                errors.append({"index": i, "error": str(exc)})
        return {"imported": len(created), "ids": created, "errors": errors}

    def import_csv(self, text):
        """CSV with columns id,name,source,amount,owner,created_on.
        History beyond creation belongs in the JSON import."""
        reader = csv.DictReader(io.StringIO(text))
        required = {"id", "name", "source", "amount"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValidationError(
                f"CSV needs columns {sorted(required)}; got {reader.fieldnames}")
        return self.import_deals([dict(row) for row in reader])

    def export_csv(self):
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["id", "name", "source", "owner", "amount",
                         "current_stage", "created_on", "last_event_on"])
        for deal in self._all():
            writer.writerow([deal.id, deal.name, deal.source, deal.owner,
                             deal.amount, deal.current_stage.value,
                             deal.created_on.isoformat(),
                             deal.last_event_on.isoformat()])
        return buffer.getvalue()

    def dashboard(self, as_of=None, stale_days=None):
        day = _date(as_of or date.today(), "as_of")
        stale = self.config.stale_days if stale_days is None else int(stale_days)
        deals = self._all()
        return _jsonable({
            "as_of": day.isoformat(),
            "deals": len(deals),
            "conversion": analytics.conversion_rates(deals),
            "time_in_stage": analytics.time_in_stage(deals, day),
            "win_rate_by_source": analytics.win_rate_by_source(deals),
            "pipeline": analytics.pipeline_value(deals),
            "forecast": analytics.forecast(deals),
            "forecast_scenarios": analytics.forecast_scenarios(deals),
            "stage_aging": analytics.stage_aging(deals, day),
            "stale_count": len(analytics.stale_deals(deals, day, stale)),
            "cohorts": analytics.cohort_by_month(deals),
            "won_by_month": analytics.won_by_month(deals),
            "cycle_time": analytics.cycle_time(deals),
            "owners": analytics.owner_summary(deals, day, stale),
        })

    def stale(self, as_of=None, stale_days=None):
        day = _date(as_of or date.today(), "as_of")
        days = self.config.stale_days if stale_days is None else int(stale_days)
        return _jsonable({"as_of": day.isoformat(), "stale_days": days,
                          "items": analytics.stale_deals(self._all(), day, days)})

    def seed(self, count=120, seed=42):
        created = []
        for deal in generate_sample_deals(count=int(count), seed=int(seed)):
            try:
                self._get(deal.id)
            except NotFoundError:
                self._save(deal)
                created.append(deal.id)
        return {"seeded": len(created),
                "note": "generated sample fixture, not real customers or revenue"}

    def health(self):
        return {"status": "ok", "deals": len(self._all())}

    def metrics(self, as_of=None):
        day = _date(as_of or date.today(), "as_of")
        deals = self._all()
        return _jsonable({
            "deals": len(deals),
            "open": sum(1 for d in deals if d.is_open),
            "won": sum(1 for d in deals if d.current_stage == Stage.WON),
            "lost": sum(1 for d in deals if d.current_stage == Stage.LOST),
            "pipeline": analytics.pipeline_value(deals),
            "forecast": analytics.forecast(deals),
            "stale_count": len(analytics.stale_deals(
                deals, day, self.config.stale_days)),
            "persisted": self.repository is not None,
        })

    def close(self):
        if self.repository is not None:
            self.repository.close()


def dumps(payload):
    return json.dumps(payload, indent=2, sort_keys=True, default=str)
