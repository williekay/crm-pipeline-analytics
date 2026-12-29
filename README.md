# CRM Pipeline Analytics

I built this to answer the questions a pipeline view usually cannot: where
do deals actually stall, which sources close, and what is the open pipeline
honestly worth. It works from deal stage history (every stage entry is a
dated event) rather than a single current-stage field, because conversion
and time-in-stage are impossible to reconstruct after the fact without
history.

Python 3.11+, standard library only. No dependencies to install.

## Architecture

```mermaid
flowchart TD
    A[HTTP client / CLI] --> B[API api.py / CLI cli.py]
    B --> C[Service service.py]
    C --> D[Domain models.py + analytics.py]
    C --> E[(SQLite deals storage.py)]
    F[fixture.py synthetic seed] --> C
    D -->|conversion, aging, stale,<br/>cohorts, cycle time, forecast| A
```

Layers: domain (`models.py`, `analytics.py`, `fixture.py`), service
(`service.py`), storage (`storage.py` + `serialization.py`), API/CLI
(`api.py`, `cli.py`), env config, typed errors, structured JSON logging.
Detail in [docs/architecture.md](docs/architecture.md) and
[docs/api.md](docs/api.md).

What it does:

- Pipeline stages new -> contacted -> qualified -> proposal -> negotiation,
  with won/lost terminal. The model rejects out-of-order history, events
  after a terminal stage, and same-stage advances, so bad data fails at
  write time instead of skewing metrics.
- Stage conversion rates from recorded history.
- Time in stage (mean/median) and stage-aging buckets; open stays measured
  to an explicit `as_of` date.
- Stale-deal list: open deals with no movement for N days, oldest first.
- Win rate by source over closed deals only, open reported separately.
- Creation-month cohorts, won-by-month, cycle time won vs lost.
- Weighted forecast with explicit per-stage probabilities, plus
  conservative/base/optimistic scenarios. Per-owner pipeline summary.
- Deal CRUD and stage advance, JSON bulk import, CSV import/export.

## Quickstart

```bash
python scripts/demo.py
PYTHONPATH=src python -m unittest discover -s tests -v
docker compose up --build   # HTTP API on :8094
```

Docker build and run verified Dec 29, 2026: image `williekay/crm-pipeline-analytics:local` built from this Dockerfile and the container health endpoint returned 200.

```python
from datetime import date
from decimal import Decimal
from crm_pipeline_analytics import Deal, Stage, StageEvent, conversion_rates

deal = Deal("d1", "Example", "referral", Decimal("2800"),
            [StageEvent(Stage.NEW, date(2026, 1, 1)),
             StageEvent(Stage.CONTACTED, date(2026, 1, 3))], owner="amy")
print(conversion_rates([deal]))
```

## Usage

```bash
PYTHONPATH=src python -m crm_pipeline_analytics seed
PYTHONPATH=src python -m crm_pipeline_analytics dashboard --as-of 2025-12-31
PYTHONPATH=src python -m crm_pipeline_analytics stale --as-of 2025-12-31 --stale-days 30
PYTHONPATH=src python -m crm_pipeline_analytics list --stage won
PYTHONPATH=src python -m crm_pipeline_analytics export > deals.csv
PYTHONPATH=src python -m crm_pipeline_analytics serve
```

HTTP: `GET /health`, `GET /metrics`, `GET /dashboard`, `GET /stale`,
`GET|POST /deals`, `POST /deals/import`, `GET|DELETE /deals/{id}`,
`POST /deals/{id}/advance`, `POST /seed`. Configuration is env-only; see
[.env.example](.env.example).

## Demo results (measured)

`python scripts/demo.py`, re-run for this README. Generated sample fixture,
120 deals, seed 42, labelled in the output as sample data, not real
customers or revenue. As of 2025-12-31:

```
Stage conversion:
           new -> contacted     67/120 55.8%
     contacted -> qualified     43/67  64.2%
     qualified -> proposal      27/43  62.8%
      proposal -> negotiation   17/27  63.0%
Time in stage medians: new 15, contacted 16, qualified 13, proposal 10, negotiation 8 days
Win rate by source (closed): website 28.6%, referral 20.0%, outreach 8.3%, partner 8.3%
open pipeline: 62 deals, CAD 401,000.00 in sample amounts
weighted forecast (open): CAD 52,762.50; won in sample: CAD 69,000.00; expected total: CAD 121,762.50
forecast scenarios: conservative CAD 95,381.25, base CAD 121,762.50, optimistic CAD 148,143.75
stale open deals (30+ days in stage): 57
cycle time: won median 53 days (10 deals), lost median 21 days (48 deals)
cohorts: 2025-09 created 39 win rate 23.5%; 2025-10 created 43 win rate 6.7%; 2025-11 created 38 win rate 19.2%
```

These numbers describe the fixture generator's behaviour, nothing else. The
point is that they are reproducible: same seed, same output, every run.
Open stays measured to the as-of date inflate the time-in-stage means; the
medians are the honest read.

32 tests, all passing locally: conversion/time-in-stage/win-rate/forecast on
hand-built data, stale/aging/cohorts/cycle-time/scenarios/owner summary,
model guards, import validation, SQLite persistence across restart, and
API/CLI integration.

## Design decisions and tradeoffs

- Stage history is the source of truth, never a current-stage field. Every
  metric derives from dated events, and the model validates history at
  construction so analytics never has to guess.
- Open stays are right-censored and labelled as such: measured to an
  explicit `as_of`, and win rates are `None` (not 0) when nothing has closed
  yet. Young cohorts and fresh sources are not punished for being young.
- Forecast probabilities are explicit inputs, echoed in the output, with
  scenario scaling on top. Nothing is learned from the data and dressed up
  as a prediction.
- Amounts are `Decimal`, serialized as strings, so storage round-trips are
  exact.

## Limitations

- Deals that skip a stage are counted where their history says they went;
  nothing is inferred. Conversion steps only count recorded transitions.
- No activity data (calls, emails), so "stale" means no stage movement,
  which is a proxy for no attention, not proof of it.
- Single pipeline shape: stages are fixed in code, not per-team config.
- No auth on the HTTP API; it binds to localhost by default.

## Roadmap

- Configurable stage sets per pipeline, stored with the data.
- Activity events alongside stage events for a truer stale signal.
- Forecast calibration: compare past weighted forecasts to actuals.

## License

MIT. See [LICENSE](LICENSE). Changes in [CHANGELOG.md](CHANGELOG.md).
