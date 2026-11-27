#!/usr/bin/env python3
"""Bakes the 9 pixel bitmap strikes of Wine's Tahoma (regular and bold) into src/font.h.

The game's text objects ask Windows for Tahoma at 9 pixels. Wine's Tahoma (LGPL 2.1 or later) carries hand made
bitmaps for exactly that size, so taking them straight from the font's EBLC/EBDT tables gives the same pixels and
spacing as the original under Wine.

The third face stands in for Arial bold (one counter on the world map asks for it): Liberation Sans Bold (SIL
Open Font License), which has Arial's widths and is what Wine uses for it, drawn without smoothing. Needs Pillow.

usage: bakefont.py tahoma.ttf tahomabd.ttf LiberationSans-Bold.ttf
"""
import struct
import sys

PPEM = 9
WRAP_PPEM = 10
FIRST, LAST = 32, 126


def be(fmt, d, o):
    return struct.unpack_from('>' + fmt, d, o)


class Font:
    def __init__(self, path, ppem=PPEM):
        self.ppem = ppem
        self.d = d = open(path, 'rb').read()
        n = be('H', d, 4)[0]
        self.table = {d[12 + 16 * i:16 + 16 * i].decode(): be('II', d, 20 + 16 * i) for i in range(n)}
        self.cmap = self.read_cmap()
        self.glyphs = self.read_strike()
        self.ascent, self.descent = self.read_vdmx() if ppem == PPEM else (0, 0)

    def read_cmap(self):
        d, base = self.d, self.table['cmap'][0]
        for i in range(be('H', d, base + 2)[0]):
            plat, enc, off = be('HHI', d, base + 4 + 8 * i)
            sub = base + off
            if plat == 3 and enc == 1 and be('H', d, sub)[0] == 4:
                segs = be('H', d, sub + 6)[0] // 2
                ends = sub + 14
                starts = ends + 2 * segs + 2
                deltas = starts + 2 * segs
                ranges = deltas + 2 * segs
                out = {}
                for s in range(segs):
                    end, start = be('H', d, ends + 2 * s)[0], be('H', d, starts + 2 * s)[0]
                    delta, ro = be('H', d, deltas + 2 * s)[0], be('H', d, ranges + 2 * s)[0]
                    for c in range(start, min(end, 0x2FF) + 1):
                        if ro:
                            g = be('H', d, ranges + 2 * s + ro + 2 * (c - start))[0]
                            g = (g + delta) & 0xFFFF if g else 0
                        else:
                            g = (c + delta) & 0xFFFF
                        out[c] = g
                return out
        raise SystemExit('no usable character map')

    def read_vdmx(self):
        """the cell height Windows uses at this size"""
        d, base = self.d, self.table['VDMX'][0]
        ratios = be('H', d, base + 4)[0]
        group = base + be('H', d, base + 6 + 4 * ratios)[0]
        for i in range(be('H', d, group)[0]):
            ph, ymax, ymin = be('Hhh', d, group + 4 + 6 * i)
            if ph == PPEM:
                return ymax, -ymin
        raise SystemExit('no vertical metrics for this size')

    def read_strike(self):
        d = self.d
        loc, dat = self.table['EBLC'][0], self.table['EBDT'][0]
        for i in range(be('I', d, loc + 4)[0]):
            r = loc + 8 + 48 * i
            if d[r + 45] != self.ppem:
                continue
            arr = loc + be('I', d, r)[0]
            glyphs = {}
            for s in range(be('I', d, r + 8)[0]):
                first, last, add = be('HHI', d, arr + 8 * s)
                sub = arr + add
                ifmt, dfmt, dofs = be('HHI', d, sub)
                metrics = None
                where = {}
                if ifmt == 1:
                    for k in range(last - first + 1):
                        a, b = be('II', d, sub + 8 + 4 * k)
                        if b > a:
                            where[first + k] = a
                elif ifmt == 3:
                    for k in range(last - first + 1):
                        a, b = be('HH', d, sub + 8 + 2 * k)
                        if b > a:
                            where[first + k] = a
                elif ifmt == 2:
                    size = be('I', d, sub + 8)[0]
                    metrics = be('BBbbB', d, sub + 12)
                    for k in range(last - first + 1):
                        where[first + k] = k * size
                elif ifmt == 4:
                    for k in range(be('I', d, sub + 8)[0]):
                        g, a = be('HH', d, sub + 12 + 4 * k)
                        where[g] = a
                elif ifmt == 5:
                    size = be('I', d, sub + 8)[0]
                    metrics = be('BBbbB', d, sub + 12)
                    for k in range(be('I', d, sub + 20)[0]):
                        where[be('H', d, sub + 24 + 2 * k)[0]] = k * size
                else:
                    raise SystemExit('index format %d' % ifmt)
                for g, off in where.items():
                    p = dat + dofs + off
                    if dfmt in (1, 2):
                        m = be('BBbbB', d, p)
                        p += 5
                    elif dfmt in (6, 7):
                        m = be('BBbbB', d, p)
                        p += 8
                    elif dfmt == 5:
                        m = metrics
                    else:
                        raise SystemExit('image format %d' % dfmt)
                    h, w, bx, by, adv = m
                    rows = []
                    bit = 0
                    for y in range(h):
                        v = 0
                        for x in range(w):
                            if d[p + (bit >> 3)] & (0x80 >> (bit & 7)):
                                v |= 1 << x
                            bit += 1
                        if dfmt in (1, 6):
                            bit = (bit + 7) & ~7          # byte aligned rows
                        rows.append(v)
                    glyphs[g] = (w, h, bx, by, adv, rows)
            return glyphs
        raise SystemExit('no %d pixel bitmaps in this font' % self.ppem)


def outline_glyphs(path, ascent):
    """9 pixel glyphs rendered from outlines without smoothing, in the same layout as the bitmap strikes"""
    from PIL import ImageFont
    font = ImageFont.truetype(path, PPEM)
    base = font.getmetrics()[0]
    out = []
    for c in range(FIRST, LAST + 1):
        ch = chr(c)
        mask, (ox, oy) = font.getmask2(ch, mode='1')
        w, h = mask.size
        rows = [sum(1 << x for x in range(w) if mask.getpixel((x, y))) for y in range(h)]
        while rows and not rows[0]:
            rows.pop(0)
            oy += 1
        while rows and not rows[-1]:
            rows.pop()
        top = ascent - base + oy - 1 if rows else 0        # one row up: where the original puts it
        out.append((ox if rows else 0, top, w if rows else 0, len(rows), int(font.getlength(ch) + 0.5), rows))
    return out


def main():
    faces = [Font(p) for p in sys.argv[1:3]]
    height = max(f.ascent + f.descent for f in faces)
    wrap = Font(sys.argv[1], WRAP_PPEM)
    with open('src/font.h', 'w') as out:
        out.write('/* Tahoma from the Wine project, its 9 pixel bitmaps, baked by tools/bakefont.py.\n'
                  ' * LGPL 2.1 or later: licenses/Wine-fonts-copyright.txt */\n')
        out.write('#define FONT_H %d\n' % height)
        out.write('typedef struct { signed char bx, top; unsigned char w, h, adv; unsigned short rows[12]; } Glyph;\n')
        out.write('/* face 0 Tahoma, 1 Tahoma bold, 2 Liberation Sans Bold (for Arial bold; OFL 1.1) */\n')
        out.write('static const Glyph font_glyphs[3][%d] = {\n' % (LAST - FIRST + 1))
        for f in faces:
            out.write(' {\n')
            for c in range(FIRST, LAST + 1):
                w, h, bx, by, adv, rows = f.glyphs[f.cmap[c]]
                if h > 12 or w > 16:
                    raise SystemExit('glyph %r is too large' % chr(c))
                out.write('  {%d,%d,%d,%d,%d,{%s}},\n' % (bx, f.ascent - by, w, h, adv, ','.join('0x%x' % v for v in rows) or '0'))
            out.write(' },\n')
        out.write(' {\n')
        for c, (bx, top, w, h, adv, rows) in zip(range(FIRST, LAST + 1), outline_glyphs(sys.argv[3], faces[0].ascent)):
            if h > 12 or w > 16:
                raise SystemExit('glyph %r is too large' % chr(c))
            out.write('  {%d,%d,%d,%d,%d,{%s}},\n' % (bx, max(0, top), w, h, adv, ','.join('0x%x' % v for v in rows) or '0'))
        out.write(' },\n')
        out.write('};\n')
        out.write('/* The widths (regular face, %d pixels) with which the original under Wine chooses where to break lines,\n'
                  ' * whatever it then draws with. Only the picture comparisons use them (KITTY_WINE_WRAP). */\n' % WRAP_PPEM)
        out.write('static const unsigned char font_wrap_adv[%d] = {%s};\n'
                  % (LAST - FIRST + 1, ','.join(str(wrap.glyphs[wrap.cmap[c]][4]) for c in range(FIRST, LAST + 1))))
    for f, name in zip(faces, ('regular', 'bold')):
        print(name, 'ascent', f.ascent, 'descent', f.descent, 'E advance', f.glyphs[f.cmap[ord('E')]][4])


if __name__ == '__main__':
    main()
