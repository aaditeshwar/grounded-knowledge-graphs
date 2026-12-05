#!/bin/sh
# Run every example, KG-guided and baseline, on SYNTHETIC data: checks that the code runs,
# that every KG indicator it uses compiles, and that the column map covers it. Not a test of results.
set -e
DATA=${1:-/tmp/corelens-synthetic}
HERE=$(cd "$(dirname "$0")/.." && pwd)
python3 "$HERE/tests/make_synthetic_data.py" "$DATA"
fail=0
if python3 "$HERE/tests/test_kgquery.py"; then echo "ok    tests/test_kgquery.py"; else echo "FAIL  tests/test_kgquery.py"; fail=1; fi
for d in "$HERE"/*/; do
  [ -f "$d/example.json" ] || continue
  for s in kg_guided baseline; do
    rm -f "$DATA"/mws/static/*.bbox_index.parquet
    extra=""
    case "$d" in *e2_drought*) [ $s = kg_guided ] && extra="--states Maharashtra,Karnataka,Telangana,Rajasthan,Gujarat" ;; esac
    if (cd "$d" && python3 $s.py --data "$DATA" $extra >/tmp/example_run.log 2>&1); then
      echo "ok    $(basename "$d")/$s.py"
    else
      echo "FAIL  $(basename "$d")/$s.py"; tail -5 /tmp/example_run.log; fail=1
    fi
  done
done
exit $fail
