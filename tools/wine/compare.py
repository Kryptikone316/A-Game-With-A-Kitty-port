#!/usr/bin/env python3
"""Compares the original (a Wine recording) with the port (every frame it drew), tick by tick.

Both ran the same test copy (mktest.py), whose money counter shows the number of ticks since the level started.
That number is read from each picture, and pictures with the same number are compared.

usage: compare.py <test folder> [--ticks a-b] [--show t1,t2,...] [--sheet out.png] [--mask x,y,w,h ...]
       the test folder holds orig.mkv (rec.sh) and port.raw (runport.sh)
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
from frames import H, W, distinct                 # noqa: E402
from mmf import App                              # noqa: E402


def to565(rgb):
    a = np.asarray(rgb, dtype=np.uint16)
    return ((a[..., 0] >> 3) << 11) | ((a[..., 1] >> 2) << 5) | (a[..., 2] >> 3)


def channels(p):
    return np.stack([(p >> 11).astype(np.int16), ((p >> 5) & 63).astype(np.int16), (p & 31).astype(np.int16)], axis=-1)


def differing(a, b, tolerance=1):
    """pixels where any channel differs by more than `tolerance` steps (blending may round differently)"""
    d = np.abs(channels(a) - channels(b))
    d[..., 1] //= 2                              # green has one more bit than the others
    return (d > tolerance).any(axis=-1)


def digit_templates(app):
    ob = next(o for o in app.objects.values() if o['name'] == 'Moneys' and o.get('digits'))
    out = []
    for h in ob['digits'][:10]:
        x = app.images[h]
        w, ht = int.from_bytes(x[10:12], 'little'), int.from_bytes(x[12:14], 'little')
        px = np.zeros((ht, w, 3), np.uint8)
        data, p, pos, row = x[24:], 0, 0, w + ((w * 3) & 1)
        while p < len(data):
            c = data[p]
            p += 1
            if c == 0:
                break
            lit = c > 128
            for _ in range(c - 128 if lit else c):
                cx, cy = pos % row, pos // row
                if cx < w and cy < ht:
                    px[cy, cx] = list(data[p:p + 3][::-1])
                pos += 1
                if lit:
                    p += 3
            if not lit:
                p += 3
        mask = px.any(axis=-1)
        out.append((to565(px), mask))
    return out


class Reader:
    """finds the counter once (by its right-most digit), then reads it from any picture"""

    def __init__(self, templates):
        self.t = templates
        self.at = None

    def match(self, img, d, x, y):
        tp, mask = self.t[d]
        h, w = tp.shape
        if x < 0 or y < 0 or x + w > W or y + h > H:
            return False
        bad = differing(img[y:y + h, x:x + w], tp) & mask
        return bad.sum() <= max(1, mask.sum() // 25)

    def locate(self, img):
        for y in range(0, 40):
            for x in range(W - 1, 0, -1):
                for d in range(10):
                    h, w = self.t[d][0].shape
                    if self.match(img, d, x - w, y) and not any(self.match(img, e, x, y) for e in range(10)):
                        self.at = (x, y)
                        return True
        return False

    def read(self, img):
        if self.at is None:
            return None
        x, y = self.at
        digits = ''
        while True:
            for d in range(10):
                w = self.t[d][0].shape[1]
                if self.match(img, d, x - w, y):
                    digits = str(d) + digits
                    x -= w
                    break
            else:
                return int(digits) if digits else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('test')
    ap.add_argument('--ticks', default='2-100000')
    ap.add_argument('--lag', type=int, default=0, help='compare original tick t with port tick t - lag')
    ap.add_argument('--tolerance', type=int, default=1, help='colour steps (in 16 bit colour) that count as equal')
    ap.add_argument('--show')
    ap.add_argument('--sheet')
    ap.add_argument('--mask', action='append', default=[], help='x,y,w,h: ignore this rectangle')
    ap.add_argument('--at', help='x,y: right edge and top of the counter, if it cannot be found by itself')
    a = ap.parse_args()
    app = App(os.path.join(HERE, '..', '..', 'work', 'wine', 'orig', 'kitty.app'))
    tpl = digit_templates(app)
    lo, hi = map(int, a.ticks.split('-'))

    raw = np.fromfile(os.path.join(a.test, 'port.raw'), dtype=np.uint16)
    port_frames = raw[:len(raw) // (W * H) * W * H].reshape(-1, H, W)
    reader = Reader(tpl)
    if a.at:
        reader.at = tuple(map(int, a.at.split(',')))
    if reader.at is None:                          # find the counter in some picture of the level first
        for i in range(60, len(port_frames), 10):
            if reader.locate(port_frames[i]):
                break
    port = {}
    for f in port_frames:
        t = reader.read(f)
        if t is not None:
            port.setdefault(t, f)                  # the title screen has no counter, so these are level ticks
    orig = {}
    seen = False
    for _, im in distinct(os.path.join(a.test, 'orig.mkv')):
        f = to565(np.asarray(im))
        t = reader.read(f)
        if t is None:
            continue
        if not seen and t > 100:
            continue
        seen = True
        orig.setdefault(t, []).append(f)
    if a.lag:
        port = {t + a.lag: f for t, f in port.items()}
    both = sorted(t for t in orig if t in port and lo <= t <= hi)
    print('counter at %s; port ticks %d, original ticks %d, compared %d (%s..%s)' % (
        reader.at, len(port), len(orig), len(both), both[0] if both else '-', both[-1] if both else '-'))
    if not both:
        return
    keep = np.ones((H, W), bool)
    for m in a.mask:
        x, y, w, h = map(int, m.split(','))
        keep[y:y + h, x:x + w] = False
    score, best = {}, {}
    for t in both:
        options = [(int((differing(o, port[t], a.tolerance) & keep).sum()), k) for k, o in enumerate(orig[t])]
        score[t], k = min(options)            # a recording can catch a half-drawn picture: take the best one
        best[t] = orig[t][k]
    vals = np.array([score[t] for t in both])
    print('differing pixels per tick (of %d): median %d, mean %.0f, max %d; identical ticks %d, under 50 pixels %d' % (
        W * H, np.median(vals), vals.mean(), vals.max(), (vals == 0).sum(), (vals < 50).sum()))
    def first(limit):
        return next((t for t in both if score[t] >= limit), '-')
    def lasting(limit, run=25):
        n = 0
        for k, t in enumerate(both):
            n = n + 1 if score[t] >= limit else 0
            if n == run:
                return both[k - run + 1]
        return '-'
    print('LASTING from tick %s (500+ pixels for 25 ticks in a row); from tick %s (50+)' % (lasting(500), lasting(50)))
    print('SUMMARY ticks %d identical %d under50 %d mean %.0f | first tick with 50+ pixels: %s, 500+: %s, 3000+: %s' % (
        len(both), (vals == 0).sum(), (vals < 50).sum(), vals.mean(), first(50), first(500), first(3000)))
    prev = None
    line = []
    for t in both:
        band = 0 if score[t] == 0 else 1 if score[t] < 50 else 2 if score[t] < 500 else 3 if score[t] < 3000 else 4
        if band != prev:
            line.append('%d:%s' % (t, ['same', '<50', '<500', '<3000', '>=3000'][band]))
            prev = band
    print('changes of level (tick:difference):', ' '.join(line[:60]), '...' if len(line) > 60 else '')
    show = [int(s) for s in a.show.split(',')] if a.show else []
    if a.sheet:
        if not show:
            show = [both[int(k * (len(both) - 1) / 5)] for k in range(6)]
        sheet = Image.new('RGB', (3 * 446, len(show) * 418), (255, 0, 255))
        for r, t in enumerate(show):
            t = min(both, key=lambda u: abs(u - t))

            def rgb(p):
                c = channels(p)
                return Image.fromarray(np.stack([c[..., 0] * 255 // 31, c[..., 1] * 255 // 63, c[..., 2] * 255 // 31], axis=-1).astype(np.uint8))
            o, p = rgb(best[t]), rgb(port[t])
            d = np.asarray(p).copy() // 3
            d[differing(best[t], port[t], a.tolerance) & keep] = (255, 0, 0)
            for k, (im, label) in enumerate([(o, 'ORIGINAL'), (p, 'PORT'), (Image.fromarray(d), 'differences')]):
                sheet.paste(im.resize((440, 402), Image.NEAREST), (k * 446, r * 418 + 14))
                ImageDraw.Draw(sheet).text((k * 446 + 2, r * 418 + 2), '%s tick %d  (%d px differ)' % (label, t, score[t]), fill=(0, 0, 0))
        sheet.save(a.sheet)


if __name__ == '__main__':
    main()
