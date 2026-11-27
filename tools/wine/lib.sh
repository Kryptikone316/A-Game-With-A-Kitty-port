# shared by the Wine tools: a private virtual display on a number nobody else is using, and the Wine environment
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
W=$ROOT/work/wine
start_x() {
  DFILE=$(mktemp "$W/.display.XXXXXX")
  Xvfb -displayfd 3 -screen 0 800x600x24 >/dev/null 2>&1 3>"$DFILE" &
  XP=$!
  for i in $(seq 50); do [ -s "$DFILE" ] && break; sleep 0.1; done
  D=$(cat "$DFILE"); rm -f "$DFILE"
  [ -n "$D" ] || { echo "no virtual display"; exit 1; }
  export DISPLAY=:$D
  export WINEPREFIX=$W/${PREFIX:-prefix} WINEDEBUG=-all WINEDLLOVERRIDES="mscoree,mshtml=d" WINEARCH=win32
  export FONTCONFIG_FILE=$ROOT/tools/wine/fonts-sharp.conf
  # the same switch for Wine's own X11 font code
  printf 'Xft.antialias: 0\nXft.rgba: none\n' | xrdb -merge 2>/dev/null || true
}
stop_x() { wineserver -k 2>/dev/null; kill $XP 2>/dev/null; wait $XP 2>/dev/null; }
