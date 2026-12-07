#!/bin/sh
# Run the KGLens query tests, the code-check tests and every example's reference code (kg_guided.py or reference.py)
# on the core-seft cache named by CORE_SEFT_DATA (see .env). Checks that the code runs; not a test of results.
HERE=$(cd "$(dirname "$0")/.." && pwd)
fail=0
for t in test_kgquery test_codecheck test_pipeline; do
  if python3 "$HERE/tests/$t.py"; then echo "ok    tests/$t.py"; else echo "FAIL  tests/$t.py"; fail=1; fi
done
for d in "$HERE"/*/; do
  ref=kg_guided.py; [ -f "$d/$ref" ] || ref=reference.py; [ -f "$d/$ref" ] || continue
  if (cd "$d" && python3 $ref --out /tmp/example_out.md >/tmp/example_run.log 2>&1 || python3 $ref >/tmp/example_run.log 2>&1); then
    echo "ok    $(basename "$d")/$ref"
  else
    echo "FAIL  $(basename "$d")/$ref"; tail -5 /tmp/example_run.log; fail=1
  fi
done
exit $fail
