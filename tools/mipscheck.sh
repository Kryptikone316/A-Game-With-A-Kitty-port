#!/bin/bash
# Same seeded run on the PC build and the MIPS test build (QEMU): every frame must be identical.
# needs ./build_host.sh and TEST=1 ./build_sf3500.sh, or MODE=verify ./build_sf3500.sh with
# BIN=build-sf3500-verify/kitty.stripped.mipsel (the release's game code). TICKS and SEED may be set.
cd "$(dirname "$0")/.."
export KITTY_CONFIG=${KITTY_CONFIG:-$PWD/tools/original.cfg}    # pictures as the original draws them, unless told otherwise
. tools/paths.sh; D=$GAMEDATA; Q=$QEMU; SR=$SYSROOT
S=work/mips; mkdir -p $S
B=${BIN:-build-sf3500-test/kitty.stripped.mipsel}; T=${TICKS:-1500}; R=${SEED:-3}
for n in 0 1 2 3 4 5 6 7 8 9 10 11 12 13; do
  KITTY_SEED=$R KITTY_FRAME=$n KITTY_HEADLESS=1 KITTY_FUZZ=$((n+R)) KITTY_HASHFILE=$S/pc$n.txt KITTY_MAXFRAMES=$T build-host/kitty "$D" $S/save_pc$n > $S/pc$n.log 2>&1
  SDL_VIDEODRIVER=dummy KITTY_SEED=$R KITTY_FRAME=$n KITTY_HEADLESS=1 KITTY_FUZZ=$((n+R)) KITTY_HASHFILE=$S/mips$n.txt KITTY_MAXFRAMES=$T \
    timeout 500 $Q -L $SR "$B" "$D" $S/save_mips$n > $S/mips$n.log 2>&1
  rc=$?
  echo "level $n rc $rc $(cmp -s $S/pc$n.txt $S/mips$n.txt && echo identical || echo DIFFERENT) $(wc -l < $S/mips$n.txt) frames"
done
