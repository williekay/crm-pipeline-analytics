# Changelog

## 0.2.0
- Layered architecture: domain analytics, service, SQLite repository,
  HTTP API, CLI subcommands.
- New analytics: stale deals, stage aging buckets, creation-month cohorts,
  won-by-month, cycle time, forecast scenarios, per-owner summary.
- Deal owner field; same-stage advance guard; id/name/source validation.
- JSON bulk import and CSV import/export; dashboard endpoint.
- Env config, typed errors, structured JSON logging.
- Dockerfile, docker-compose, Makefile, `.env.example`, docs.
- Tests expanded from 11 to 32.

## 0.1.0
- Stage-history model, conversion, time-in-stage, win rate by source,
  weighted forecast, seeded sample fixture and demo.
