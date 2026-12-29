# CRM Pipeline Analytics

I built this to answer the questions a pipeline view usually cannot: where do
deals actually stall, which sources close, and what is the open pipeline
honestly worth. It works from deal stage history (every stage entry is a dated
event) rather than a single current-stage field, because conversion and
time-in-stage are impossible to reconstruct after the fact without history.

Python 3.11+, standard library only. No dependencies to install.

## What it does

- Pipeline stages: new -> contacted -> qualified -> proposal -> negotiation,
  with won/lost as terminal outcomes.
- Stage conversion rates: of the deals that reached a stage, how many reached
  the next one, straight from their recorded history.
- Time in stage: mean and median days per stage. Deals still sitting in a
  stage are measured up to an explicit `as_of` date.
- Win rate by source over closed deals only, with open deals reported
  separately so a source full of fresh deals is not punished.
- Weighted forecast: open amount times an explicit per-stage close
  probability, plus won amount, with the probabilities echoed in the output.

## Architecture

```
  Deal (models.py)     amount, source, chronological StageEvent history
       |
  analytics.py         conversion_rates / time_in_stage /
                       win_rate_by_source / pipeline_value / forecast
       |
  fixture.py           deterministic generated sample deals (seeded)
```

The model rejects out-of-order history and any event after a terminal stage,
so bad data fails at construction instead of skewing the metrics.

## Quickstart

```bash
python scripts/demo.py
PYTHONPATH=src python -m unittest discover -s tests -v
```

```python
from datetime import date
from decimal import Decimal
from crm_pipeline_analytics import Deal, Stage, StageEvent, conversion_rates

deal = Deal("d1", "Example", "referral", Decimal("2800"),
            [StageEvent(Stage.NEW, date(2026, 1, 1)),
             StageEvent(Stage.CONTACTED, date(2026, 1, 3))])
print(conversion_rates([deal]))
```

## Demo (measured)

`python scripts/demo.py` runs offline on a generated sample fixture: 120
sample deals, seed 42, labelled in the output as sample data, not real
customers or revenue. Measured output as of 2025-12-31:

- Conversion: new -> contacted 67/120 (55.8%), contacted -> qualified 43/67
  (64.2%), qualified -> proposal 27/43 (62.8%), proposal -> negotiation 17/27
  (63.0%)
- Time in stage medians: new 15 days, contacted 16, qualified 13, proposal
  10, negotiation 8 (open stays measured to the as-of date, which inflates
  the means; the medians are the honest read)
- Win rate by source (closed deals): website 28.6%, referral 20.0%, outreach
  8.3%, partner 8.3%
- Open pipeline: 62 deals, CAD 401,000.00 in sample amounts
- Weighted forecast: CAD 52,762.50 open, CAD 69,000.00 won in the sample,
  CAD 121,762.50 expected total

These numbers describe the fixture generator's behaviour, nothing else. The
point is that they are reproducible: same seed, same output, every run.

## Tests

11 tests, all passing (`PYTHONPATH=src python -m unittest discover -s tests`).
They cover conversion counts on a hand-built dataset, time-in-stage with open
stays, win rate excluding open deals, weighted forecast math, history
validation, and fixture determinism.

## Limitations

Honest list:

- Forecast probabilities are fixed defaults (5/10/25/50/75%), not learned from
  historical close rates. They are inputs, and the output echoes them.
- Time in stage is right-censored for open deals: a deal still in "new" has
  not finished its stay, so means overstate completed stays.
- No persistence, importers, or CRM API integration. Deals are constructed in
  code; wiring this to a real CRM export is the obvious next step.
- Stage skips are counted as recorded; a deal that jumps new -> proposal
  shows up in neither contacted nor qualified conversion denominators beyond
  what its history says.

## License

MIT. See [LICENSE](LICENSE).
