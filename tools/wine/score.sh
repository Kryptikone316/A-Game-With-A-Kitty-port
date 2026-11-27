#!/bin/bash
# usage: score.sh <test names...> : rerun the port on tests already recorded and print one line each
cd "$(dirname "$0")/../.."
. tools/paths.sh
for t in "$@"; do
  tools/wine/runport.sh work/wine/$t 2300
  R=$($PYTHON -B tools/wine/compare.py work/wine/$t 2>/dev/null)
  echo "$t $(echo "$R" | grep ^SUMMARY | cut -c9-)"
  echo "    $(echo "$R" | grep ^LASTING)"
  rm -f work/wine/$t/port.raw
done
