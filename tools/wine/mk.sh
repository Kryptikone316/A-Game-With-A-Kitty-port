#!/bin/bash
# usage: mk.sh <name> [mktest options...]  -> work/wine/<name>/ holds a runnable test copy (game data: keep local)
cd "$(dirname "$0")/../.."
W=work/wine; T=$W/$1; shift
mkdir -p "$T"; cp $W/orig/*.dll $W/orig/*.xm "$T/"
python3 -I tools/wine/mktest.py $W/orig/kitty.app "$T/kitty.app" "$@"
