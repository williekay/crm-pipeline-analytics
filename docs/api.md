# API and CLI reference

Base URL locally: `http://127.0.0.1:8094`. Amounts are strings. Dates `YYYY-MM-DD`.

| Method | Path | Description |
|---|---|---|
| GET | `/health`, `/metrics?as_of=` | counts, pipeline, forecast, stale count |
| GET | `/dashboard?as_of=&stale_days=` | conversion, time-in-stage, win rate, aging, cohorts, cycle time, owners, scenarios |
| GET | `/stale?as_of=&stale_days=` | open deals with no movement, oldest first |
| GET | `/deals?limit=&offset=&stage=&source=&owner=` | list, filtered/paginated |
| POST | `/deals` | create `{id, name, source, amount, owner?, created_on?}` or with full `history[]` |
| POST | `/deals/import` | bulk JSON import with per-item errors |
| GET/DELETE | `/deals/{id}` | fetch / delete |
| POST | `/deals/{id}/advance` | `{stage, on?}`; closed/same-stage/backwards moves return 409 |
| POST | `/seed` | synthetic sample fixture `{count?, seed?}` |

CLI: `python -m crm_pipeline_analytics seed|create|list|show|advance|dashboard|stale|import-csv|export|serve`.
CSV import columns: `id,name,source,amount,owner,created_on`.
