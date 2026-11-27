# A Game with a Kitty - Datafrog SF3500 port

## The game belongs to its creators

All credit for *A Game with a Kitty* goes to the people who made it:

- **Bernie** - code and the game itself ([Origami Hero](https://www.origamihero.com/ori6/games.php), Bernie's game
  development page)
- **Fallen Angel Industries** (faind.com) - the game was developed for them, and at the end of it Bernie thanks the
  colleagues there
- **Sean Cameron** - the music

This port is a tribute to their game. It was made out of appreciation for it, in the hope that others can enjoy it
on a handheld too. It seeks no credit of its own. It is unofficial: it is not affiliated with or endorsed by the
game's creators.

## What this is

The original is a Windows game from 2005, made with Multimedia Fusion 1.5. This port is a new program,
written in C, that reads the original game files and runs them on the Datafrog SF3500.

**The game is not included.** No graphics, sound, music, text, levels or game logic from it is in this project.
Each player downloads the original ([download page](https://www.caiman.us/scripts/fw/f1977.html)) and copies
`kitty.zip`, as it is, into the port's `gamedata/` folder. Setup and controls are in
[package-src/README.txt](package-src/README.txt).

## Where it differs from the original

The aim is to play like the original, checked picture by picture against it running under Wine. On purpose, or
because of the handheld:

- An opening menu: Play Game, Settings (sound, volume, speed, scenery, music mixing, reset save), Exit Game.
- "Exit" on the title menu, in place of the window's close button.
- Dialogue lines wrap so that no word is cut off.
- By default, the two heaviest places draw one scenery layer less, and the music is mixed at half rate. Both can be
  set back to full.
- Saves use the port's own file format.

## Known issues

- Comparison recordings of Cave 1 and the Plain still drift apart from the original later in the run.
- Not yet checked against the original: bosses, finishing levels, and the ending.

## Building

- Handheld: `./build_sf3500.sh`, then `./package.sh`. It needs the SF3500 MIPS toolchain (`SF3500_TC`) with SDL2 in
  its sysroot. With the game data (`GAMEDATA`) and QEMU (`QEMU`) it first records a play profile for the compiler;
  `PGO=0` skips that. [tools/paths.sh](tools/paths.sh) shows where the scripts look.
- PC, for development: `./build_host.sh` (`SAN=1` adds memory checks).
- Checks: `tools/launchertest.py`, `tools/samecheck.sh`, `tools/mipscheck.sh`, `tools/fuzzall.sh`, and the Wine
  comparison tools in `tools/wine/`. They need your own copy of the game.

How the runtime works, and what was measured against the original, is in [DEV-NOTES.md](DEV-NOTES.md).

## Licence

The port's code is free software under the **GNU General Public License, version 3 or later** ([LICENSE](LICENSE)).
That licence covers the port only: it gives no rights to the game, which remains its creators'. Code and fonts from
others keep their own licences, listed in [NOTICE.md](NOTICE.md).
