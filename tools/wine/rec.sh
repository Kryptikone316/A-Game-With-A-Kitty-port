#!/bin/bash
# Records the ORIGINAL under Wine on a hidden display (run on the host, not in the editor's sandbox).
# usage: rec.sh <test folder with kitty.app + .xm> <output.mkv> <seconds>
# Only the game's 220x201 window is recorded (it opens centred on the 800x600 screen), losslessly, at 100 pictures a second.
. "$(dirname "$0")/lib.sh"
T=$1; OUT=$2; SECS=$3
start_x
# also clean up when interrupted, so no game or virtual display is left running
trap 'stop_x; rm -f "$T/kittyapp.exe"' EXIT
trap 'exit 130' INT TERM HUP
cp "$T/kitty.app" "$T/kittyapp.exe"; cd "$T"
ffmpeg -loglevel error -y -f x11grab -draw_mouse 0 -framerate 100 -video_size 220x201 -i :$D+290,199 -t $SECS -c:v ffv1 "$OUT" &
FP=$!
wine kittyapp.exe > wine.log 2>&1 &
wait $FP
