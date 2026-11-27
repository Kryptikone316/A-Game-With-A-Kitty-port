#!/bin/bash
# Assembles package/ (what goes on the card: "A Game with a Kitty.sh" + agamewithakitty/). Needs build_sf3500.sh output.
set -e
cd "$(dirname "$0")"
BIN=build-sf3500/kitty.stripped.mipsel
[ -f "$BIN" ] || { echo "build first: ./build_sf3500.sh"; exit 1; }
if grep -q KITTY_HEADLESS "$BIN"; then echo "refusing to package a test build"; exit 1; fi
P=package/agamewithakitty
mkdir -p "$P/gamedata" "$P/licenses"
cp "package-src/A Game with a Kitty.sh" package/
cp package-src/run.sh package-src/config.txt package-src/README.txt package-src/NOTICE.md package-src/boxart.png "$P/"
cp package-src/licenses/* "$P/licenses/"
cp "$BIN" "$P/kitty.mipsel"
cat > "$P/gamedata/PUT-KITTY.ZIP-HERE.txt" <<'EOT'
Copy kitty.zip (the original download) into this folder, then start the port.
Download: https://www.caiman.us/scripts/fw/f1977.html
EOT
chmod +x "package/A Game with a Kitty.sh" "$P/run.sh" "$P/kitty.mipsel"
# nothing of the game may be in the package
if find package -iname '*.app' -o -iname '*.xm' -o -iname 'kitty.zip' -o -iname '*.exe' | grep -q .; then echo "game files found in package/"; exit 1; fi
md5sum "$P/kitty.mipsel"
echo "package ready: package/"
