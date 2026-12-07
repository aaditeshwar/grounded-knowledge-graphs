#!/bin/sh
# Run the KGLens query tests, the code-check tests and every example's reference code (kg_guided.py)
# on the core-seft cache named by CORE_SEFT_DATA (see .env). Checks that the code runs; not a test of results.
HERE=$(cd "$(dirname "$0")/.." && pwd)
fail=0
for t in test_kgquery test_codecheck; do
  if python3 "$HERE/tests/$t.py"; then echo "ok    tests/$t.py"; else echo "FAIL  tests/$t.py"; fail=1; fi
done
for d in "$HERE"/*/; do
  [ -f "$d/kg_guided.py" ] || continue
  if (cd "$d" && python3 kg_guided.py --out /tmp/example_out.md >/tmp/example_run.log 2>&1 || python3 kg_guided.py >/tmp/example_run.log 2>&1); then
    echo "ok    $(basename "$d")/kg_guided.py"
  else
    echo "FAIL  $(basename "$d")/kg_guided.py"; tail -5 /tmp/example_run.log; fail=1
  fi
done
exit $fail
