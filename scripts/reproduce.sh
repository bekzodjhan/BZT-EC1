#!/bin/sh
# Reproduce every number in docs/RESULTS_SUMMARY.md from a clean checkout.
set -eu
cd "$(dirname "$0")/.."

echo "== native path (optional, but the speed numbers need it)"
make -C csrc libbzt.so || echo "WARN: no C compiler; native rows will say 'absent'"

echo "== tests"
python3 -m pytest tests -q

echo "== self test (formats + native parity)"
python3 -m core.cli self-test

echo "== selector smoke test"
python3 -m core.cli select --dataset market_cents --max-abs 1e-6 > /dev/null

echo "== benchmarks"
python3 -m core.cli benchmark --suite all
./csrc/bench_v14 --csv > results/native_bench.csv || echo "WARN: native bench skipped"

echo "== report"
python3 -m core.cli reproduce-report

echo "== experiment records"
python3 -m core.cli experiment verify

echo "done: results/ (accuracy, speed, quant, compression, pareto, native_bench, REPORT.md)"
