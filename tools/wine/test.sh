#!/bin/bash
# usage: test.sh <name> <seconds to record> [mktest options...]
# builds the test copy, runs it in the original and in the port. Compare with compare.py work/wine/<name>.
cd "$(dirname "$0")/../.."
K=$PWD; N=$1; SECS=$2; shift 2
tools/wine/mk.sh "$N" "$@" || exit 1
T=$K/work/wine/$N
timeout $((SECS + 100)) flatpak-spawn --host "$K/tools/wine/rec.sh" "$T" "$T/orig.mkv" "$SECS"
tools/wine/runport.sh "$T" $((SECS * 50))
grep -E 'unsupported|CRASH|ERROR' "$T/port.log" | sort | uniq -c
