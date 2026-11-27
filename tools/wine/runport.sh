#!/bin/bash
# usage: runport.sh <test folder> <frames> : runs the port (test build) on the same test copy and keeps every frame
cd "$(dirname "$0")/../.."
export KITTY_CONFIG=$PWD/tools/original.cfg            # pictures as the original draws them
T=$(cd "$1" && pwd)
KITTY_SEED=1 KITTY_HEADLESS=1 KITTY_WINE_WRAP=1 KITTY_RAWSTREAM=$T/port.raw KITTY_MAXFRAMES=$2 ${BIN:-build-host/kitty} "$T" "$T/save" > "$T/port.log" 2>&1
