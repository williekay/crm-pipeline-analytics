# Architecture

| Layer | Module | Responsibility |
|---|---|---|
| API | `api.py` | HTTP routes, error mapping |
| CLI | `cli.py` | seed, create, list, show, advance, dashboard, stale, import-csv, export, serve |
| Service | `service.py` | CRUD/advance workflows, JSON+CSV import/export, dashboard assembly |
| Domain | `models.py`, `analytics.py`, `fixture.py` | stage history model; conversion, aging, stale, cohorts, cycle time, forecast scenarios, owner summary; synthetic fixture |
| Storage | `storage.py`, `serialization.py` | SQLite repository; amounts as strings, history as JSON |
| Cross-cutting | `config.py`, `errors.py`, `logging_conf.py` | env config, typed errors, JSON logs |

Decisions:

- Stage history is the source of truth, never a single current-stage field.
  Conversion, time-in-stage, stale detection, and cycle time all derive
  from dated events; the model rejects out-of-order, post-terminal, and
  same-stage events at write time so metrics cannot be skewed by bad data.
- Open stays are right-censored: time-in-stage and stale counts measure to
  an explicit `as_of` date, and rates are None (not 0) when nothing has
  closed yet. Young cohorts are not punished for being young.
- Forecast probabilities are explicit inputs with conservative/base/
  optimistic scaling, echoed in the output. Nothing is learned from the
  data and dressed up as a prediction.
