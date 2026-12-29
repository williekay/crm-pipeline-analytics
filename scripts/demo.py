#!/usr/bin/env python3
"""Run the pipeline analytics demo. Works from a fresh clone, no install needed."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from crm_pipeline_analytics.demo import run_demo
if __name__ == "__main__":
    run_demo()
