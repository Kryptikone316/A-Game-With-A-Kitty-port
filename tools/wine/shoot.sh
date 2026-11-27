#!/bin/bash
# usage: shoot.sh <test folder> <picture prefix> <seconds...>: whole-screen pictures after each delay, then the window list
. "$(dirname "$0")/lib.sh"
T=$1; P=$2; shift 2
start_x
# also clean up when interrupted, so no game or virtual display is left running
trap 'stop_x; rm -f "$T/kittyapp.exe"' EXIT
trap 'exit 130' INT TERM HUP
cp "$T/kitty.app" "$T/kittyapp.exe"; cd "$T"
wine kittyapp.exe > wine.log 2>&1 &
n=0
for t in "$@"; do sleep $t; n=$((n+1)); ffmpeg -loglevel error -y -f x11grab -draw_mouse 0 -video_size 800x600 -i :$D -frames:v 1 "$P$n.png"; done
for id in $(xdotool search --onlyvisible --name "" 2>/dev/null); do echo "win $id '$(xdotool getwindowname $id)'"; done
