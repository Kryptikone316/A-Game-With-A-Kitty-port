# Developer notes

A small Multimedia Fusion 1.5 runtime in C that reads the player's kitty.zip at start-up (no cache, no unpacked
copy). No game content, level logic included, is in the source or the package. The game's data is in `kitty.app`
and its `.xm` files; `kitty.exe` is only a Windows starter.

## Layout
- `src/load.c` zip, decompression, parsing; `src/run.c` objects, animation, movement, collision, scrolling;
  `src/events.c` event interpreter; `src/ext.c` array extension and saves
- `src/render.c`, `audio.c`, `input.c`, `main.c`, `plat_sdl.c`; `plat/` the handheld's display, sound and pad code
- the port's own additions: `src/launcher.c` (opening menu), `menu.c` (title "Exit"), `config.c` (`config.txt`)
- `tools/pame.py`, `mmf.py`, `dump.py` (readable event listings in `work/dump/`: game content, keep local),
  `render.py`, `bakefont.py` (makes `src/font.h`), `textfit.py` (every message fits its box)

## Build and test hooks
`./build_host.sh` (`SAN=1` adds memory checks), `./build_sf3500.sh` (`TEST=1` for the hook build), `./package.sh`.
Where the scripts look for the toolchain, game data and QEMU: `tools/paths.sh`.

Test builds only: `KITTY_HEADLESS`, `KITTY_SHOTS` + `KITTY_SHOT_FRAMES`, `KITTY_MAXFRAMES`,
`KITTY_JOY="frame:mask,..."`, `KITTY_FUZZ=seed`, `KITTY_SEED`, `KITTY_FRAME=n` (with `KITTY_ARRAY=name` the player
is placed from that save), `KITTY_HASHFILE`, `KITTY_RAWSTREAM`, `KITTY_TRACE=n` (a tick interval, not a file) +
`KITTY_TRACEOBJ=",99,119,"`, `KITTY_ROW="program:line,from,to"` (why an event row did not run), `KITTY_LOAD=n`,
`KITTY_CONFIG=file`, `KITTY_LAUNCHER=1` (show the opening menu), `KITTY_WINE_WRAP=1` (wrap text as under Wine).

## Comparing with the original under Wine
`tools/wine/mktest.py` builds TEST COPIES of kitty.app (scripted keys as game variables, `Random(n)` -> 0, the money
counter shows the tick, jump straight to a level). `test.sh` records the original and runs the port on one copy;
`compare.py` matches pictures by tick; `score.sh` reruns the port on saved recordings; `batch.sh` does all levels.
The tools expect your unzipped download in `work/wine/orig/`.
Recordings are game content: they stay in `work/wine/` (not in git). Run ONE Wine run at a time (cleanup stops the
prefix's wineserver). The Wine prefix needs font smoothing off (`tools/wine/fonts-sharp.conf`).

Things that crash or hang the original when editing it: event data must stay "compressed"; only 16 game variables
exist (writing past them overwrites the event tables); activate/deactivate-group actions store byte offsets to the
group row, which must be recalculated; the counter object cannot hold alterable values and stops at 9999. A count
kept in the counter itself read one ahead, so the clock lives on the player detector's value Z.

mktest.py can also question the original directly: `--overlap-lab`, `--edge` (finds another object's side with the
original's own overlap test), `--snap`, `--constant`, `--restore`, `--nudge`, `--copy-row`, `--group-x`,
`--probe`. Rows put "just before line N" land in the order they are inserted.

## Fusion behaviour, measured against the original
- Tick order: movement and animation, THEN the sprites' picture state is fixed, then events. An event's change to a
  sprite shows next tick; if the view moved during the tick, everything is repainted with the new state.
- **"A overlaps B": A is where it is now; B is where it was drawn** (the picture state fixed before this tick's
  events, and again after a scroll repaint). Instances made during the pass count where they are. The Lake Asgath
  push block depends on it: the push row nudges the block 1 px just before asking whether the player's detector
  overlaps it, and works only because the nudge is not seen. Scored on 14 recordings: with "every B drawn" no
  recording lost identical frames (15,443 -> 16,072 in all; the Plain's mean difference rose 0.5% while it gained
  22 identical frames). "Visible B only" scored worse; "box-collision B only" scored the same but gets a direct
  test with a hidden B wrong.
- Collision compares pixels only when BOTH objects use fine detection; if either uses boxes, rectangles decide.
- Counters, lives, bars and the KcBoxB background boxes show their current value and position.
- `XLeftFrame` etc. give the new view as soon as a Center action has run. "Don't follow the frame" objects are
  moved along by the scroll. "Start of frame" rows run first.
- Animation: the timing counter runs on across animation changes; a picture changes when the counter goes PAST 100.
  An object whose first animation has more than one picture is one step into it when created.
- When a forced (non-looping) animation ends, its last picture stays for that tick; the next tick switches to the
  normal animation without counting time, and the counter is still past 100, so the tick after moves on. (Tested
  and rejected: on a repaint caused by scrolling, keeping the old pictures and moving only the positions.)
- "Force animation frame" also MOVES the animation to that picture. The game uses force + restore in one row as
  "jump to picture n": the death sequence (rewinds at picture 2 until the countdown restarts the game), attacks,
  doors, switches, two enemies.
- Ink 2 = the sprite's colours inverted (the death flash; the only ink the events set besides normal).
- An expression or a relative position naming another object counts that object's instances from the NEWEST and
  pairs them with the instances an action is working through: the action's newest takes the newest, the next takes
  the next, wrapping round. One player sent to "the other door" so gets the newest door (levels hold older spares
  outside the frame; taking the oldest sent the tower's doors to empty sky: lower door 109 -> 387 of 599 identical),
  and each of Tower 2's chains gets its middle piece between its own post and ball (whole chain identical in the
  matched pictures; two chain recordings improved, 21 others unchanged). Subject order in other actions (such as
  "spread value") is not measured.
- "Create X at Y" creates one X per selected Y. A destroyed object stays selectable until the end of the event pass.
- Backdrops painted later with "not an obstacle" CLEAR the obstacle map under them.
- Solid backdrops placed PAST a level's edges count. Beside the first areas' way out stands a wall just outside the
  left edge, with a gap for the way out; without it a high jump sails over the exit and falls for ever. The
  obstacle map therefore covers them (up to 640 px past an edge). Measured at the Plain's left edge: airborne, the
  original holds the player at x = 4; same jump, 150 of 150 pictures identical. All 14 recordings are unchanged.
  The right, top and bottom edges follow the same rule but were not measured separately.
- Decimal constants: the single-precision copy is used, and results are narrowed to float before truncation.
- Lives pictures ignore the image hotspot. Quick-backdrop solid fills honour semi-transparency.
- 50 ticks a second.

## Where the port differs on purpose
- **Text:** under Wine the original breaks lines using the widths of 10 px regular Tahoma, draws with the object's
  own font (bold for dialogue) and cuts at the box's sides, losing the ends of words. The port breaks lines with the
  drawn font's widths; all dialogue then fits in 3 lines (`tools/textfit.py`). What real Windows did is unverified.
  Arial bold = Liberation Sans Bold.
- **Title "Exit":** the original relied on the window's close button. The menu sits 7 px higher and its box has one
  more tile row. The "Exit" lettering is the port's own.
- **Opening menu:** settings are written to `config.txt`. `fps` is the game's speed (25-50; 50 is the original): it
  sets the tick rate, while game time stays counted in ticks. Reset renames `*.sav` to `*.sav.erased`.
- **Leaving:** level -SELECT-> title; title Exit, SELECT there, or the game's own quit -> opening menu; its Exit
  Game -> the handheld's menu. SELECT + START (held 500 ms) leaves from anywhere.
- **Lighter defaults:** one scenery layer less in the two heaviest places, and music mixed at 24 kHz (against full
  mixing, correlation 0.99 or better on all 10 tracks).
- Saves use the port's own format.

## Speed
The first cave is the heaviest place (about 255 objects; some 400 object-on-object and 365 object-on-wall tests a
tick). The handheld has one 74Kc core, and the music mixer shares it.
- Wall tests compare one bit per pixel, 32 at a time, and remember their answer; pictures are copied by precomputed
  solid stretches; the other side of an overlap row is gathered once and kept until it changes; constant event
  parameters skip the expression evaluator; `ifloor()` uses the FPU's truncation (the library `floor()` is software
  there, and was called about 3,650 times a tick). sin/cos/atan2 are rare: tables are not worth it.
- On the handheld the cave's event logic, not drawing or video output, was the limit. Light music mixing costs about
  1.8 ms a tick there. At 45 fps with full scenery, nearly all pictures were drawn in time; at 50 it was marginal.
- The release is built with `-flto -mplt -fno-pic -no-pie` and profile-guided optimisation (the build script plays
  several levels under QEMU first; `PGO=0` skips it). An instruction count showed no saving (3.84 against 3.91
  million MIPS instructions a tick), so the gain on the device is unproven. QEMU wall time does not show speed
  differences; use `tools/mipscount.sh`.
- `tools/samecheck.sh` before and after gives a fingerprint per frame, to prove a speed change alters nothing.
- `log.txt` on the handheld has a timing line per area.

## Checks
- `tools/launchertest.py [binary]`: opening menu, settings, reset and every way of leaving (`NO_PACED=1` skips the
  real-time cases, which need a display driver).
- `tools/fuzzall.sh` (with the `SAN=1` build): random input on all 14 frames.
- `tools/mipscheck.sh`: PC and MIPS (QEMU) pictures must be identical (`MODE=verify` build + `BIN=` checks the
  release's game code).

## Known differences still open
- The recordings of Cave 1 and the Plain still drift apart from the original later in the run. Plain: the player and
  an enemy match to tick 478; its launched spikes take their first step one tick earlier in the port (same event
  order, camera still; not explained), and play diverges at tick 703. Cave 1 is not diagnosed. Lake Asgath has brief
  mismatches, the first over 500 pixels at tick 1195.
- A death on a hazard in the Plain: the blinking and restart run one tick early. A death in the first town matches.
- Tower 2's spiked balls: their spinning picture is out of step with the original in some ticks (positions of the
  chains match).
- Tower 1 / Windy Whiskers, tick 99: the area banner's box vanishes one tick before its text (cosmetic).
- See-through blending rounds one 16-bit colour step differently (invisible).
- Event row flag 0x0080 is on nearly every row that creates an object or plays a sound; its meaning is unknown.

## Assumed or not done
- Platform-type backdrops are treated as solid on every side.
- Ball and path movement speed is speed/8 pixels a tick; objects far outside the view are never paused.
- "Only one action when event loops" is taken as "the row was not true on the previous tick".
- Not done: frame fade transitions, the two off-screen formatted-text objects, the unused MIDI, importing the
  Windows save file.
- Not checked against the original: bosses, finishing levels, the ending, sound.
