"""CRM pipeline analytics over deal stage history."""
from .analytics import (conversion_rates, forecast, pipeline_value,
                        time_in_stage, win_rate_by_source)
from .fixture import generate_sample_deals
from .models import Deal, Stage, StageEvent
__all__ = ["Deal", "Stage", "StageEvent", "conversion_rates", "forecast",
           "pipeline_value", "time_in_stage", "win_rate_by_source",
           "generate_sample_deals"]
