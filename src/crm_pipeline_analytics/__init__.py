"""CRM pipeline analytics over deal stage history."""
from .analytics import (cohort_by_month, conversion_rates, cycle_time, forecast,
                        forecast_scenarios, owner_summary, pipeline_value,
                        stage_aging, stale_deals, time_in_stage,
                        win_rate_by_source, won_by_month)
from .errors import ConflictError, NotFoundError, PipelineError, ValidationError
from .fixture import generate_sample_deals
from .models import Deal, Stage, StageEvent
from .service import PipelineService

__all__ = ["Deal", "Stage", "StageEvent", "PipelineService",
           "conversion_rates", "forecast", "forecast_scenarios",
           "pipeline_value", "time_in_stage", "win_rate_by_source",
           "stale_deals", "stage_aging", "cohort_by_month", "won_by_month",
           "cycle_time", "owner_summary", "generate_sample_deals",
           "PipelineError", "ValidationError", "NotFoundError", "ConflictError"]
__version__ = "0.2.0"
