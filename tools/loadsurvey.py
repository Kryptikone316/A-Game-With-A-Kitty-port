#!/usr/bin/env python3
"""Finds heavy spots: starts every screen at its own entrance and with the kitty put down all over it, lets each
run, and reports objects alive, wall checks, picture area handled, and this PC's logic and drawing time per tick.
The PC times only rank places against each other; they are not the handheld's.

usage: loadsurvey.py <test binary> <frame numbers...>     writes work/prof/survey-<frame>.json
"""
import json
import os
import re
import subprocess
import sys

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, 'tools')
from mmf import App                                                     # noqa: E402

GAME = os.environ.get('GAMEDATA', os.path.abspath('work/gamedata'))
BIN = sys.argv[1]
app = App('work/wine/orig/kitty.app')


def run(frame, at, seed=1):
    d = 'work/prof/survey/%d_%s' % (frame, 'start' if at is None else '%d_%d' % at)
    os.makedirs(d, exist_ok=True)
    env = dict(os.environ, KITTY_LOAD='600', KITTY_SEED=str(seed), KITTY_HEADLESS='1', KITTY_FRAME=str(frame),
               KITTY_MAXFRAMES='1201')
    if at is not None:
        values = dict(life=3, intro=1, moneys=0, frame=frame + 1, x=at[0], y=at[1], dir=0, run=1, glide=1, climb=1, charge=1)
        open(d + '/save1.sav', 'w').write('kittysave 1\n' + ''.join('i\t%s\t%d\n' % kv for kv in values.items()))
        env['KITTY_ARRAY'] = 'save1'
    out = subprocess.run([BIN, GAME, d], env=env, capture_output=True, text=True, timeout=300).stderr
    rows = re.findall(r'load tick (\d+): alive (\d+) view (-?\d+),(-?\d+) backdrop-checks/tick (\d+) screens/picture ([\d.]+) \|', out)
    times = re.findall(r'^perf[^\[]*\[.*?\].*?logic ([\d.]+) a tick, drawing ([\d.]+) a picture', out, re.M)
    stayed = len(re.findall(r'^kitty: frame', out, re.M)) <= 2
    if len(rows) < 2 or not times:
        return {'at': at, 'stayed': False}
    last = rows[1]
    return {'at': at, 'stayed': stayed, 'alive0': int(rows[0][1]), 'alive': int(last[1]), 'view': [int(last[2]), int(last[3])],
            'walls': int(last[4]), 'screens': float(last[5]), 'logic': float(times[-1][0]), 'draw': float(times[-1][1])}


for n in map(int, sys.argv[2:]):
    f = app.frames[n]
    res = [run(n, None)]
    for y in range(120, max(121, f['h']), 220):
        for x in range(130, f['w'], 300):
            res.append(run(n, (x, y)))
    json.dump({'name': f.get('name'), 'w': f['w'], 'h': f['h'], 'runs': res}, open('work/prof/survey-%d.json' % n, 'w'))
    good = [r for r in res if r.get('stayed')]
    views = {tuple(r['view']) for r in good}
    print('%2d %-18s %4dx%-4d spots %3d (stayed %3d, views %3d)  alive %s-%s  walls %s  screens %.1f-%.1f' % (
        n, str(f.get('name'))[:18], f['w'], f['h'], len(res), len(good), len(views),
        min((r['alive'] for r in good), default='-'), max((r['alive'] for r in good), default='-'),
        max((r['walls'] for r in good), default='-'), min((r['screens'] for r in good), default=0),
        max((r['screens'] for r in good), default=0)), flush=True)
