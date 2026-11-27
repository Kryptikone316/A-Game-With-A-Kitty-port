#!/usr/bin/env python3
"""Drives the launcher with scripted buttons in the headless test build and checks what it does."""
import glob
import os
import subprocess
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.environ.get('GAMEDATA', HERE + '/work/gamedata')
BIN = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else HERE + '/build-host/kitty')
KEY = {'L': 1, 'R': 2, 'U': 4, 'D': 8, 'A': 16, 'B': 32, 'X': 256, 'START': 1024, 'SELECT': 2048}
failures = 0
runs = 0


def run(keys, shots=(), config=None, save=False, ticks=None, start=20, gap=12, paced=False):
    """keys: list of button names (or ('A', frames held)); returns (log, folder, last frame number used)"""
    d = tempfile.mkdtemp(dir=HERE + '/work/launcher')
    os.makedirs(d + '/save')
    os.makedirs(d + '/shots')
    if config is not None:
        open(d + '/config.txt', 'w').write(config)
    if save:                       # a made-up save: partway into the first cave (the save's screen number is ours + 1)
        values = dict(life=3, intro=1, x=1830, y=338, frame=6, dir=1)
        open(d + '/save/save1.sav', 'w').write('kittysave 1\n' + ''.join('i\t%s\t%d\n' % kv for kv in values.items()))
    joy, t, marks = [], start, {}
    for k in keys:
        if k.startswith('shot:'):
            marks[k[5:]] = t - 3
            continue
        if k.startswith('wait:'):
            t += int(k[5:])
            continue
        if '+' in k:                                   # two held together: "SELECT+START:frames", first one first
            names, frames = k.split(':')
            one, two = names.split('+')
            joy += ['%d:%d' % (t, KEY[one]), '%d:%d' % (t + 3, KEY[one] | KEY[two]), '%d:0' % (t + 3 + int(frames))]
            t += 3 + int(frames) + gap
            continue
        joy += ['%d:%d' % (t, KEY[k]), '%d:0' % (t + 4)]
        t += gap
    env = dict(os.environ, KITTY_LAUNCHER='1', KITTY_SEED='1', KITTY_HEADLESS='1', KITTY_JOY=','.join(joy) or '1:0',
               KITTY_MAXFRAMES=str(ticks or t + 60))
    if marks:
        env.update(KITTY_SHOTS=d + '/shots', KITTY_SHOT_FRAMES=','.join(str(v) for v in marks.values()))
    if paced:                                          # real time, as on the handheld, with a silent sound device
        del env['KITTY_HEADLESS']
        env.update(SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')
    p = subprocess.run([BIN, GAME, d + '/save'], cwd=d, env=env, capture_output=True, text=True, timeout=120)
    open(d + '/log.txt', 'w').write(p.stderr)
    bad = [w for w in ('AddressSanitizer', 'runtime error', 'CRASHED') if w in p.stderr]
    if bad:                                            # some of these do not stop the program: look every time
        check('no memory error or crash in %s' % d, False, p.stderr[p.stderr.find(bad[0]):][:600])
    global runs
    runs += 1
    pictures = {name: '%s/shots/frame%06d.bmp' % (d, n) for name, n in marks.items()}
    return p.stderr, d, pictures


def check(what, good, detail=''):
    global failures
    failures += not good
    print('%s  %s%s' % ('ok  ' if good else 'FAIL', what, '' if good else '   <- ' + detail[-300:]))


def cfg(d):
    out = {}
    if os.path.exists(d + '/config.txt'):
        for line in open(d + '/config.txt'):
            line = line.split('#')[0]
            if '=' in line:
                k, v = [x.strip() for x in line.split('=', 1)]
                out[k] = v
    return out


os.makedirs(HERE + '/work/launcher', exist_ok=True)
entered = lambda log: log.count('frame 0 "Start"')

log, d, _ = run(['wait:100'])
check('nothing pressed: stays in the launcher, game not started', not entered(log) and 'settings:' not in log, log)
log, d, _ = run(['A'], ticks=400)
check('A on Play Game starts the game', entered(log) == 1 and 'Exit' not in log, log)
check('playing without touching settings writes no config file', not os.path.exists(d + '/config.txt'))
log, d, _ = run(['START'], ticks=300)
check('START on Play Game starts the game', entered(log) == 1, log)
log, d, _ = run(['D', 'D', 'A'])
check('Exit Game leaves cleanly without starting the game', 'Exit Game chosen' in log and 'exit code 0' in log and not entered(log), log)
log, d, _ = run(['U', 'A'])
check('UP from the top wraps to Exit Game', 'Exit Game chosen' in log, log)

# settings: sounds off, music off, volume down three, fps down two, scenery on one, mixing full, then Back and Play
keys = ['D', 'A', 'A', 'D', 'R', 'D', 'L', 'L', 'L', 'D', 'L', 'L', 'D', 'R', 'D', 'R', 'D', 'D', 'A', 'U', 'A']
log, d, _ = run(keys, ticks=700)
c = cfg(d)
check('changed settings are saved', c == dict(sounds='off', music='off', volume='70', fps='40', background='sky', music_mixing='full', background_button='off'), str(c))
check('...and used when the game starts', 'settings: background sky, music off (mixing full), sounds off, volume 70, fps 40' in log, log)
log2, d2, _ = run(['A'], config=open(d + '/config.txt').read(), ticks=300)
check('...and read back on the next run', 'settings: background sky, music off (mixing full), sounds off, volume 70, fps 40' in log2, log2)

log, d, _ = run(['D', 'A', 'D', 'D', 'D'] + ['R'] * 5 + ['B', 'wait:20'])
check('FPS goes no higher than 50, so pressing RIGHT writes nothing', not os.path.exists(d + '/config.txt'), str(cfg(d)))
log, d, _ = run(['A'], config='fps = 60\n', ticks=300)
check('a settings file asking for 60 gets 50', 'fps 50' in log, log)
log, d, _ = run(['D', 'A', 'D', 'D', 'D'] + ['L'] * 8 + ['B', 'wait:20'])
check('FPS stops at 25', cfg(d).get('fps') == '25', str(cfg(d)))
log, d, _ = run(['D', 'A', 'D', 'D'] + ['L'] * 12 + ['B', 'wait:20'])
check('volume stops at 0', cfg(d).get('volume') == '0', str(cfg(d)))
log, d, _ = run(['D', 'A', 'R', 'R', 'B', 'wait:20'])
check('changing a setting and changing it back writes nothing', not os.path.exists(d + '/config.txt'), str(cfg(d)))
log, d, _ = run(['A'], config='background = full\nmusic = light\nbackground_button = off\n', ticks=300)
check('a settings file from the previous build still reads as intended', 'background full, music on (mixing light), sounds on, volume 100, fps 50' in log, log)

# reset save: row 7 (index 6)
to_reset = ['D', 'A', 'U', 'U', 'A']
for how, key in (('A', 'A'), ('B', 'B'), ('START', 'START')):
    log, d, _ = run(to_reset + [key, 'wait:20'], save=True)
    check('reset save, then %s: the save is kept' % how, os.path.exists(d + '/save/save1.sav') and 'erased' not in log, log)
log, d, _ = run(to_reset + ['X', 'wait:20'], save=True)
check('reset save, then X: the save is gone (an unused copy is kept)', not os.path.exists(d + '/save/save1.sav') and os.path.exists(d + '/save/save1.sav.erased'), str(os.listdir(d + '/save')))
log, d, _ = run(to_reset + ['X', 'wait:20'])
check('reset with no save does no harm', not os.listdir(d + '/save'), str(os.listdir(d + '/save')))

# after a reset the game has nothing to load: title menu Load must do nothing
play_then_load = ['B', 'U', 'A', 'wait:300', 'D', 'A', 'wait:120']
log, d, _ = run(to_reset + ['X'] + play_then_load, save=True)
check('after the reset, Load in the game finds nothing', entered(log) == 1 and 'Cave 1' not in log, log)
log, d, _ = run(to_reset + ['A'] + play_then_load, save=True)
check('without the reset, Load in the game works', 'Cave 1' in log, log)

# a button still held from the launcher must not reach the title screen
log, d, p = run(['A', 'wait:40', 'shot:intro'], ticks=200)
px = Image.open(p['intro']).convert('RGB').getpixel((5, 5)) if os.path.exists(p['intro']) else None
check('the press that starts the game does not skip its intro', px is not None and sum(px) < 40, str(px))
# leaving in steps: the game's own exits come back to the launcher
back = lambda log: log.count('kitty: back to the launcher')
games = lambda log: log.count('kitty: settings: background')
title_exit = ['A', 'wait:300', 'D', 'D', 'A', 'wait:30']
log, d, _ = run(title_exit + ['wait:150'])
check('title menu Exit returns to the launcher and waits there', back(log) == 1 and games(log) == 1 and 'Exit Game chosen' not in log, log)
log, d, _ = run(title_exit + ['D', 'D', 'A'])
check('...from where Exit Game leaves the port', back(log) == 1 and 'Exit Game chosen' in log and 'exit code 0' in log, log)
log, d, p = run(title_exit + ['A', 'wait:40', 'shot:again', 'wait:300', 'D', 'A', 'wait:150'], save=True)
black = sum(Image.open(p['again']).convert('RGB').getpixel((5, 5))) < 40 if os.path.exists(p['again']) else False
check('...or Play Game starts afresh: intro again, and Load works', games(log) == 2 and black and 'Cave 1' in log, log)
log, d, _ = run(['A', 'wait:300', 'SELECT', 'wait:60'])
check('SELECT on the title screen returns to the launcher', back(log) == 1 and games(log) == 1, log)
log, d, _ = run(['A', 'wait:300', 'D', 'A', 'wait:150', 'SELECT', 'wait:60'], save=True)
check('SELECT in a level goes to the title screen only', 'Cave 1' in log and entered(log) == 2 and back(log) == 0, log)
log, d, _ = run(['A', 'wait:300', 'D', 'A', 'wait:150', 'SELECT', 'wait:320', 'SELECT', 'wait:60', 'D', 'D', 'A'], save=True)
check('...a second SELECT to the launcher, then out', back(log) == 1 and 'Exit Game chosen' in log, log)
log, d, _ = run(title_exit + ['D', 'A', 'D', 'D', 'D', 'D', 'R', 'B', 'U', 'A', 'wait:60'])
check('settings changed between two games apply to the second', 'background fewer' in log and 'background sky' in log and games(log) == 2, log)
log, d, _ = run(title_exit * 4 + ['wait:60'])
check('four games in a row, each returning to the launcher', back(log) == 4 and games(log) == 4 and 'CRASH' not in log, log)

# SELECT + START leaves the port from anywhere (real time: it must be held half a second)
quit_all = lambda log: 'SELECT+START held' in log and 'exit code 0' in log and back(log) == 0
if not os.environ.get('NO_PACED'):                  # the MIPS build needs the handheld's display to run in real time
    for order in ('SELECT+START', 'START+SELECT'):
        log, d, _ = run(['wait:20', order + ':60', 'wait:30'], paced=True)
        check('launcher: %s leaves the port, no game started' % order, quit_all(log) and games(log) == 0, log)
    log, d, _ = run(['wait:20', 'D', 'SELECT+START:60', 'wait:30'], paced=True)
    check('launcher, cursor on Settings: SELECT+START leaves the port', quit_all(log), log)
    log, d, _ = run(['D', 'A', 'SELECT+START:60', 'wait:30'], paced=True)
    check('settings screen: SELECT+START leaves the port', quit_all(log) and games(log) == 0, log)
    log, d, _ = run(['wait:20', 'SELECT+START:10', 'wait:40'], paced=True, ticks=140)
    check('launcher: a brief SELECT+START does nothing', 'SELECT+START held' not in log and games(log) == 0, log)
    for order in ('SELECT+START', 'START+SELECT'):
        log, d, _ = run(['A', 'wait:300', order + ':60', 'wait:30'], paced=True)
        check('title screen: %s leaves the port' % order, quit_all(log) and games(log) == 1, log)
    log, d, _ = run(['A', 'wait:300', 'D', 'A', 'wait:100', 'SELECT+START:60', 'wait:30'], paced=True, save=True)
    check('in a level: SELECT+START leaves the port', quit_all(log) and 'Cave 1' in log, log)
    log, d, _ = run(['A', 'wait:300', 'D', 'A', 'wait:100', 'START', 'wait:40', 'SELECT+START:60', 'wait:30'], paced=True, save=True)
    check('while paused: SELECT+START leaves the port', quit_all(log), log)
    log, d, _ = run(title_exit + ['wait:40', 'SELECT+START:60', 'wait:30'], paced=True)
    check('back in the launcher after a game: SELECT+START leaves the port', 'SELECT+START held' in log and 'exit code 0' in log and back(log) == 1, log)
for how, keys in (('B', ['D', 'A', 'B', 'D', 'A']), ('A on Back', ['D', 'A', 'U', 'A', 'D', 'A'])):
    log, d, _ = run(keys + ['wait:20'])
    check('%s returns from Settings to the main list' % how, 'Exit Game chosen' in log, log)

# pictures of each screen, for a person to look at
log, d, p = run(['wait:20', 'shot:1main', 'D', 'A', 'shot:2settings', 'D', 'D', 'D', 'L', 'L', 'shot:3fps', 'D', 'D', 'D', 'shot:4reset', 'A', 'shot:5confirm', 'X', 'shot:6erased'], save=True)
names = sorted(p)
sheet = Image.new('RGB', (3 * 224, 2 * 205), (255, 0, 255))
for i, name in enumerate(names):
    sheet.paste(Image.open(p[name]).convert('RGB'), (i % 3 * 224, i // 3 * 205))
sheet.resize((sheet.width * 3, sheet.height * 3), Image.NEAREST).save(HERE + '/work/launcher/screens.png')
print('%d failure(s) in %d runs; screens in work/launcher/screens.png' % (failures, runs))
sys.exit(failures != 0)
