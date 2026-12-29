from __future__ import annotations
from datetime import date
from .analytics import (conversion_rates, forecast, pipeline_value,
                        time_in_stage, win_rate_by_source)
from .fixture import generate_sample_deals

def run_demo() -> None:
    deals = generate_sample_deals(count=120, seed=42)
    as_of = date(2025, 12, 31)
    print("CRM pipeline analytics demo")
    print("Data: generated sample fixture (seed 42), not real customers or revenue.")
    print(f"sample deals: {len(deals)}  as of: {as_of.isoformat()}")
    print()
    print("Stage conversion:")
    for row in conversion_rates(deals):
        rate = f"{row['rate']:.1%}" if row["rate"] is not None else "n/a"
        print(f"  {row['from']:>12} -> {row['to']:<12} {row['converted']:>3}/{row['reached']:<3} {rate}")
    print()
    print("Time in stage (days, open stays measured to as-of):")
    for stage, stats in time_in_stage(deals, as_of).items():
        print(f"  {stage:>12}: mean {stats['mean_days']}, median {stats['median_days']}, "
              f"samples {stats['samples']}")
    print()
    print("Win rate by source (closed deals only):")
    for source, entry in win_rate_by_source(deals).items():
        rate = f"{entry['win_rate']:.1%}" if entry["win_rate"] is not None else "n/a"
        print(f"  {source:>10}: won {entry['won']}, lost {entry['lost']}, "
              f"open {entry['open']}, win rate {rate}")
    print()
    pipe = pipeline_value(deals)
    fc = forecast(deals)
    print(f"open pipeline: {pipe['open_count']} deals, CAD {pipe['open_amount']:,.2f}")
    print(f"weighted forecast (open): CAD {fc['weighted_open']:,.2f}")
    print(f"won amount in sample: CAD {fc['won_amount']:,.2f}")
    print(f"expected total: CAD {fc['expected_total']:,.2f}")

if __name__ == "__main__":
    run_demo()
