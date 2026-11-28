A GAME WITH A KITTY (v1.4) - Datafrog SF3500 port
==================================================

THE GAME
  A Game with a Kitty is by BERNIE, developed for FALLEN ANGEL INDUSTRIES, with music by
  SEAN CAMERON. All credit for it is theirs.
  This port is an unofficial tribute to their game, made so that more people can enjoy it on
  a handheld. It is not affiliated with or endorsed by them.
  The game is NOT included here. The port is a new program that reads the original files.

SETTING UP
  1. Download the game from  https://www.caiman.us/scripts/fw/f1977.html
     (author's page: https://www.origamihero.com/ori6/games.php)
  2. Copy the downloaded kitty.zip, as it is, into
     roms/ports/agamewithakitty/gamedata/
     (The unzipped files - kitty.app and the .xm music files - work too.)
  3. Start "A Game with a Kitty" and choose Play Game.
  The download's kitty.exe is only the Windows starter; the port does not use it.

CONTROLS
  D-pad ............ move; UP talks to someone, enters doors
  A or B ........... jump / choose in the menu (the original's Shift key)
  X, Y, L1 or R1 ... run (Ctrl); UP + run = charge. Both are learned during the game.
  START ............ pause
  SELECT ........... back to the title screen; on the title screen, to the opening menu (Esc)
  SELECT + START ... hold half a second to leave at once
  To talk, stand beside the character, facing them. For switches and save points, stand in
  front of them.

THE OPENING MENU
  Play Game ........ start the game with your settings
  Settings ......... see below
  Exit Game ........ back to the handheld's menu
  UP and DOWN choose, A selects. In Settings, LEFT and RIGHT change a value and B goes back.

SETTINGS
  Sound effects .... on or off
  Music ............ on or off
  Volume ........... sounds and music together, on top of the handheld's own volume
  FPS .............. 25 to 50. This is the SPEED of the whole game: 50 (normal) is the
                     original, full speed. Lower numbers play slower and keep up better in
                     busy places.
  Scenery .......... background in the first cave and Lake Asgath. "Fewer" (normal) leaves out
                     one layer to draw faster; "Full" is as in the original.
  Music mixing ..... "Light" (normal) leaves more time for the game and loses a little of the
                     music's brightness; "Full" is full quality.
  Reset save data .. erases your saved game and all progress, to play as if for the first time.
                     It asks first: press X to erase.
  Changes are kept in config.txt (which can also be edited by hand).

LEAVING, ONE STEP AT A TIME
  In the game, SELECT goes back to the game's title menu.
  On the title menu, Exit (or SELECT) goes back to the opening menu.
  On the opening menu, Exit Game returns to the handheld's menu.
  SELECT + START, held for half a second, returns straight to the handheld's menu from anywhere.

SAVING
  The game saves where the original does. Saves are kept in roms/ports/agamewithakitty/save/.
  Your gamedata folder is never changed. After "Reset save data" the old file stays behind as
  save1.sav.erased, which the game never reads; renaming it back to save1.sav undoes the reset.

PROBLEMS
  roms/ports/agamewithakitty/log.txt records the last run.

LICENCE
  The port's code is under the GNU General Public License, version 3 or later (licenses/).
  That covers the port only, not the game. See NOTICE.md.
  Source code: https://github.com/Kryptikone316/A-Game-With-A-Kitty-port
