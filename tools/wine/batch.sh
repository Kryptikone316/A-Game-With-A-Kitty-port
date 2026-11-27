#!/bin/bash
# usage: batch.sh <seconds> <level numbers...> : the same scripted play in each level, original against port.
# One at a time (the Wine runs share a prefix). The report goes to work/wine/batch.txt.
cd "$(dirname "$0")/../.."
. tools/paths.sh
SECS=$1; shift
KEYS="60:R,100:RJ,130:R,170:RJ,200:R,250:RJ,290:R,350:-,360:L,400:LJ,430:L,470:-,480:R,520:RJ,560:R,600:RJ,640:R,700:RJ,740:R,800:-,810:J,830:-,850:R,860:RC,900:RCJ,940:RC,1000:-,1010:U,1030:-,1040:L,1100:LJ,1140:L,1200:R,1300:RJ,1330:R,1500:-"
for n in "$@"; do
  t=lv$n
  echo "== level $n" >> work/wine/batch.txt
  tools/wine/test.sh $t $SECS --level $n --have run,glide,climb,charge --keys "$KEYS" >> work/wine/batch.txt 2>&1
  $PYTHON -B tools/wine/compare.py work/wine/$t 2>&1 | grep -v -E 'vost|out#|muxer' | cut -c1-600 >> work/wine/batch.txt
  rm -f work/wine/$t/port.raw       # large, and runport.sh makes it again
done
echo "BATCH DONE" >> work/wine/batch.txt
