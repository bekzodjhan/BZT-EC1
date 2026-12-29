#!/bin/sh
# Reproduce every number in docs/RESULTS.md from a clean checkout.
set -eu
cd "$(dirname "$0")/.."
python3 -m pytest tests -q
python3 -m core.cli self-test
python3 -m core.cli benchmark --suite all
python3 -m core.cli reproduce-report
echo "results written to results/ (accuracy.csv, speed.csv, environment.txt, REPORT.md)"
