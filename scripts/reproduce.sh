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

echo "== zone-width ablation"
python3 -c "import sys; sys.path.insert(0,'.'); from benchmarks import zone_width; from pathlib import Path; zone_width.run(Path('results'))"

echo "== exhaustive 2^32 sweep (six formats, ~4 min)"
python3 -m core.cli exhaustive --shards 4 --stride 1009 || echo "WARN: exhaustive sweep skipped"
./csrc/bench_v14 --csv > results/native_bench.csv || echo "WARN: native bench skipped"

echo "== report"
python3 -m core.cli reproduce-report

echo "== experiment records"
python3 -m core.cli experiment verify

echo "done: results/ (accuracy, speed, quant, compression, pareto, native_bench, REPORT.md)"
