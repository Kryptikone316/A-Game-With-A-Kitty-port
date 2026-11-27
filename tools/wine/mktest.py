#!/usr/bin/env python3
"""Builds a TEST COPY of the game's kitty.app whose behaviour can be compared exactly between the original (Wine)
and the port. Both load the same file, so any difference in what they draw is a difference between the engines.

  - every "key down / key pressed" condition reads a game variable that rows added here set on given ticks,
    so no outside input is needed and both sides get it on exactly the same tick
  - every Random(n) becomes Random(1), which is always 0
  - in levels, the money counter shows the number of ticks since the level started (identifies each picture)
  - the title screen can jump straight to a level with chosen health, position and abilities

The output contains the game's data: keep it in work/, never publish it.

Usage: mktest.py kitty.app out.app [--level N] [--keys "tick:UDLRJC,..."] [--at x,y] [--have run,glide,...]
       --keys: from that tick (counted from the level's start) exactly these keys are held
               (L R U D arrows, J Shift, C Control, - none)
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from pame import chunks, load

KEYS = {'L': 0x25, 'U': 0x26, 'R': 0x27, 'D': 0x28, 'J': 0x10, 'C': 0x11}
ORDER = [0x25, 0x26, 0x27, 0x28, 0x10, 0x11]
# Game variables used by the test rows. The game uses 0..5, and the original has room for only 16: writing past
# that silently destroys its event tables. 6..11: key held, 12: which key went down this tick (1..6), 13: clock.
DOWN0, PRESSED, CLOCK = 6, 12, 13

u16 = lambda b, o: struct.unpack_from('<H', b, o)[0]


def chunk(cid, body, flags=0):
    return struct.pack('<HHI', cid, flags, len(body)) + body


def deflate_fixed(data):
    """One block in the Clickteam flavour: type 5 (fixed codes), final bit, then literals only."""
    bits, nbits, out = 0, 0, bytearray()

    def put(v, n):                      # least significant bit first
        nonlocal bits, nbits
        bits |= v << nbits
        nbits += n
        while nbits >= 8:
            out.append(bits & 255)
            bits >>= 8
            nbits -= 8

    def huff(code, n):                  # Huffman codes go most significant bit first
        put(int(format(code, '0%db' % n)[::-1], 2), n)

    put(5, 3)
    put(1, 1)
    for c in data:
        if c < 144:
            huff(0x30 + c, 8)
        else:
            huff(0x190 + c - 144, 9)
    huff(0, 7)                          # end of block (symbol 256)
    if nbits:
        out.append(bits & 255)
    return bytes(out)


def packed(cid, body):
    """The runtime insists on compressed event data."""
    return chunk(cid, struct.pack('<I', len(body)) + deflate_fixed(body), 1)


def raw_chunks(b, o):
    while o + 8 <= len(b):
        cid, flags, size = struct.unpack_from('<HHI', b, o)
        yield cid, b[o:o + 8 + size]
        o += 8 + size
        if cid == 0x7F7F:
            return


# ---------------------------------------------------------------- records
def param(ptype, data):
    return struct.pack('<HH', len(data) + 4, ptype) + data


def e_int(v):
    return struct.pack('<bBHi', -1, 0, 8, v)


def e_str(s):
    d = s.encode('latin1') + b'\0'
    return struct.pack('<bBH', -1, 3, 4 + len(d)) + d


def expr(ptype, tokens, cmp=0):
    return param(ptype, struct.pack('<h', cmp) + tokens + b'\0\0')


_ident = [0xE000]


def cond(t, n, params=(), obj=0, lst=0, flags=32, flags2=0, deft=0, ident=None):
    if ident is None:
        _ident[0] += 1
        ident = _ident[0]
    body = struct.pack('<bbHhBBBBH', t, n, obj, lst, flags, flags2, len(params), deft, ident) + b''.join(params)
    return struct.pack('<H', len(body) + 2) + body


def act(t, n, params=(), obj=0, lst=0, deft=0):
    body = struct.pack('<bbHhBBBB', t, n, obj, lst, 0, 0, len(params), deft) + b''.join(params)
    return struct.pack('<H', len(body) + 2) + body


def row(conds, acts, line=900):
    body = struct.pack('<BBHHHHH', len(conds), len(acts), 0, 0, 0, line, 0) + b''.join(conds) + b''.join(acts)
    return struct.pack('<h', -(len(body) + 2)) + body


def p_global(i):
    return param(49, struct.pack('<HH', i, 0))


def c_global(i, v):
    return cond(-1, -8, [p_global(i), expr(23, e_int(v))])


def a_set(i, v):
    return act(-1, 3, [p_global(i), expr(22, e_int(v))])


def a_add(i, v):                                      # "subtract" with a negative number
    return act(-1, 4, [p_global(i), expr(22, e_int(-v))])


def rows(make_cond, acts):
    """one row per six actions: the original crashes on a long "start of frame" row"""
    return [row([make_cond()], acts[i:i + 6]) for i in range(0, len(acts), 6)]


C_START = lambda: cond(-3, -1, flags=0)
C_ALWAYS = lambda: cond(-1, -1)


def split_row(r):
    nc, na = r[2], r[3]
    o = 14
    cs, as_ = [], []
    for i in range(nc + na):
        n = u16(r, o)
        (cs if i < nc else as_).append(r[o:o + n])
        o += n
    return r[4:14], cs, as_


def join_row(head, cs, as_):
    body = bytes([len(cs), len(as_)]) + head + b''.join(cs) + b''.join(as_)
    return struct.pack('<h', -(len(body) + 2)) + body


def params_of(rec, hl):
    o = hl
    out = []
    while o + 4 <= len(rec):
        n = u16(rec, o)
        if n < 4:
            break
        out.append(rec[o:o + n])
        o += n
    return out


def fix_random(rec, hl):
    """Random(n) -> Random(1): the literal right after each Random token becomes 1."""
    rec = bytearray(rec)
    o = hl
    while o + 4 <= len(rec):
        n, t = u16(rec, o), u16(rec, o + 2)
        if n < 4:
            break
        if t in (15, 22, 23, 27, 45, 46):
            q = o + 6
            after_random = False
            while q + 4 <= o + n:
                tt, num, size = struct.unpack_from('<bBH', rec, q)
                if tt == 0 and num == 0:
                    break
                if after_random and tt == -1 and num == 0:
                    struct.pack_into('<i', rec, q + 4, 1)
                after_random = tt == -1 and num == 1
                q += size
        o += n
    return bytes(rec)


def patch_cond(rec):
    t, n = struct.unpack_from('<bb', rec, 2)
    if t == -6 and n in (-1, -2):
        vk = u16(params_of(rec, 14)[0], 4)
        if vk in ORDER:
            flags2 = rec[9]
            ident = u16(rec, 12)
            k = ORDER.index(vk)
            if n == -1:                                   # "pressed": equal, or for NOT, different
                return cond(-1, -8, [p_global(PRESSED), expr(23, e_int(k + 1), cmp=1 if flags2 & 1 else 0)], flags=rec[8], ident=ident)
            return cond(-1, -8, [p_global(DOWN0 + k), expr(23, e_int(0 if flags2 & 1 else 1))], flags=rec[8], ident=ident)
    return fix_random(rec, 14)


def group_params(programs):
    """Where each group's header row and each activate/deactivate setting sits, as byte offsets in the event block."""
    groups, refs, off = {}, [], 0
    for pi, prog in enumerate(programs):
        for ri, r in enumerate(prog):
            h, cs, as_ = split_row(r)
            q = off + 14
            for i, rec in enumerate(cs + as_):
                hl = 14 if i < len(cs) else 12
                o = hl
                for prm in params_of(rec, hl):
                    size, ptype = struct.unpack_from('<HH', prm)
                    if ptype == 38:
                        groups.setdefault((pi, struct.unpack_from('<H', prm, 6)[0]), off)
                    if ptype == 39:
                        gid = struct.unpack_from('<H', prm, 8)[0]
                        refs.append((pi, ri, off, q + o, gid))
                    o += size
                q += len(rec)
            off += len(r)
    return groups, refs


def token_of(obj, lst, letter):
    return struct.pack('<bBHHhH', 2, 16, 10, obj, lst, ord(letter) - ord('A'))


def say(rec, text):
    """an action whose only string is "Hi!" gets another string"""
    old = e_str('Hi!')
    if old not in rec:
        return rec
    head, o, params = rec[:12], 12, []
    for prm in params_of(rec, 12):
        if old in prm:
            size, ptype = struct.unpack_from('<HH', prm)
            prm = param(ptype, prm[4:].replace(old, e_str(text)))
        params.append(prm)
    body = head[2:] + b''.join(params)
    return struct.pack('<H', len(body) + 2) + body


def link_groups(programs):
    """An activate/deactivate setting holds the distance from itself to the start of the group's header row, and
    the original follows it blindly: recompute them after any change of size."""
    groups, refs = group_params(programs)
    for pi, ri, row_off, param_off, gid in refs:
        if (pi, gid) not in groups:
            continue
        r = bytearray(programs[pi][ri])
        struct.pack_into('<i', r, param_off + 4 - row_off, groups[(pi, gid)] - param_off)
        programs[pi][ri] = bytes(r)


def parse_events(ev):
    start = 0x2e + 4 * u16(ev, 0x2c)
    head = ev[:start]
    o = start + 8
    programs = []
    while ev[o:o + 4] == b'ERev':
        size = struct.unpack_from('<I', ev, o + 4)[0]
        o += 8
        end = o + size
        rows = []
        while o < end:
            rs = -struct.unpack_from('<h', ev, o)[0]
            rows.append(ev[o:o + rs])
            o += rs
        programs.append(rows)
    return head, programs, ev[o:]


def build_events(head, programs, tail):
    blobs = [b''.join(p) for p in programs]
    total = sum(map(len, blobs))
    return head + b'ERes' + struct.pack('<I', total) + b''.join(
        b'ERev' + struct.pack('<I', len(b)) + b for b in blobs) + tail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('app')
    ap.add_argument('out')
    ap.add_argument('--level', type=int, help='jump to this frame number (0 based) from the title screen')
    ap.add_argument('--keys', default='', help='"tick:keys,..." e.g. "20:R,60:RJ,64:R,90:-"')
    ap.add_argument('--at', help='x,y: start position (uses the game\'s own load path)')
    ap.add_argument('--have', default='', help='abilities to own: run,glide,climb,charge')
    ap.add_argument('--life', type=int, default=3, help='health at the start of the level')
    ap.add_argument('--overlap-lab', help='"x,y,LINE;..." at tick 30 the detector is put at each x,y and asked the overlap '
                    'condition of event line LINE; case i adds 2**i to its value M (show it with --probe OBJ:=M)')
    ap.add_argument('--snap', help='LINE[,y]: just before event line LINE of the first list, the detector stores its X (or Y) '
                    'in its value M every tick (show it with --probe OBJ:=M)')
    ap.add_argument('--edge', help='BEFORE,OVERLAPLINE,FROM,TO: just before event line BEFORE, every tick, the detector is tried at '
                    'each X in FROM..TO and its value M counts those where the overlap condition of OVERLAPLINE holds')
    ap.add_argument('--nudge', help='ACTIONLINE: with --edge, first (with the detector put in the block) a copy of the first '
                    'action of event line ACTIONLINE runs under the overlap condition, so only what overlaps is selected')
    ap.add_argument('--group-x', help='LINE,GROUP: just before event line LINE, value M of the detector takes 1000 + the X that the '
                    'object group GROUP (32768 + n) stands for in an expression there')
    ap.add_argument('--constant', help='BEFORE,ACTIONLINE,V: just before event line BEFORE, every tick, a copy of the first action of '
                    'event line ACTIONLINE with the plain number V as its value')
    ap.add_argument('--copy-row', help='BEFORE,LINE: an exact copy of event line LINE is put just before event line BEFORE')
    ap.add_argument('--restore', help='like --constant, but put in after the --edge rows (to take a trial move back at once)')
    ap.add_argument('--moneys-obj', default='Moneys')
    ap.add_argument('--keep-input', action='store_true', help='leave the keyboard conditions alone')
    ap.add_argument('--say', help='replace the opening line "Hi!" with this text (for finding the text layout rules)')
    ap.add_argument('--probe', help='OBJECT:LETTER - the counter shows 100 * tick + that alterable value, taken at the end of each tick (ticks below 100); OBJECT:x - it shows the object\'s X')
    ap.add_argument('--only', default='input,random,money,rows', help='for fault finding: which edits to make')
    a = ap.parse_args()
    a.only = set(a.only.split(','))

    data, _ = load(a.app)
    p = -1
    while True:
        p = data.index(b'PAME', p + 1)
        if data[p + 16:p + 18] == b'\x23\x22':
            break
    names = object_names(data, p)

    script = []
    for item in filter(None, a.keys.split(',')):
        tick, keys = item.split(':')
        script.append((int(tick), {KEYS[k] for k in keys if k != '-'}))
    script.sort(key=lambda s: s[0])

    out = bytearray(data[:p + 16])
    frame_no = 0
    for cid, raw in raw_chunks(data, p + 16):
        if cid != 0x3333:
            out += raw
            continue
        sub_out = bytearray()
        subs = list(raw_chunks(raw, 8))
        placed = []
        for sid, sraw in subs:
            if sid == 0x3338:
                body = next(chunks(sraw, 0))[1]
                for k in range(struct.unpack_from('<I', body)[0]):
                    placed.append(struct.unpack_from('<HHhhI', body, 4 + 12 * k)[1])
        for sid, sraw in subs:
            if sid != 0x333D:
                sub_out += sraw
                continue
            ev = next(chunks(sraw, 0))[1]
            sub_out += packed(0x333D, patch_frame(ev, frame_no, a, script, placed, names))
        sub_out += raw[8 + sum(len(s) for _, s in subs):]      # anything after the frame's terminator
        out += chunk(0x3333, bytes(sub_out))
        frame_no += 1
    out += data[len(data):]
    with open(a.out, 'wb') as f:
        f.write(out)


def object_names(data, p):
    names = {}
    for cid, body in chunks(data, p + 16):
        if cid != 0x2229:
            continue
        o = 4
        cur = None
        while o + 8 <= len(body):
            size = struct.unpack_from('<I', body, o + 4)[0]
            sid, sb = next(chunks(body, o))
            o += 8 + size
            if sid == 0x4444:
                cur = u16(sb, 0)
            elif sid == 0x4445:
                names[cur] = sb.split(b'\0')[0].decode('latin1')
    return names


def patch_frame(ev, frame_no, a, script, placed, names):
    head, programs, tail = parse_events(ev)
    money_template = None
    # 1. keys and random numbers in the game's own rows
    for prog in programs:
        for i, r in enumerate(prog):
            h, cs, as_ = split_row(r)
            cs = [c if (a.keep_input or 'input' not in a.only) else patch_cond(c) for c in cs]
            new = []
            for ac in as_:
                if 'random' in a.only:
                    ac = fix_random(ac, 12)
                if a.say is not None:
                    ac = say(ac, a.say)
                t, n, obj = struct.unpack_from('<bbH', ac, 2)
                if 'money' in a.only and t == 7 and n == 48 and obj in placed and names.get(obj) == a.moneys_obj and frame_no > 0:
                    money_template = ac
                    # the game's own "show the money" action becomes "do nothing" (same length)
                    ac = ac[:2] + struct.pack('<bbHhBBBB', -1, 0, 0, 0, 0, 0, 0, 0) + ac[12:]
                new.append(ac)
            prog[i] = join_row(h, cs, new)

    # 2. the test's own rows, in front of everything: the tick counter and the scripted keys
    first = []
    first += rows(C_START, [a_set(CLOCK, 0), a_set(PRESSED, 0)] + [a_set(DOWN0 + k, 0) for k in range(6)])
    n_start = len(first)
    first += rows(C_ALWAYS, [a_add(CLOCK, 1), a_set(PRESSED, 0)])
    held = set()
    if frame_no > 0:
        for tick, keys in script:
            acts = [a_set(DOWN0 + k, 1 if vk in keys else 0) for k, vk in enumerate(ORDER)]
            fresh = [k for k, vk in enumerate(ORDER) if vk in keys and vk not in held]
            if len(fresh) > 1:
                raise SystemExit('tick %d: only one key can go down per tick' % tick)
            if fresh:
                acts.append(a_set(PRESSED, fresh[0] + 1))
            held = keys
            first += rows(lambda: c_global(CLOCK, tick), acts)
    if frame_no == 0 and a.level is not None:
        acts = []
        values = {'life': a.life, 'moneys': 0}
        for name in filter(None, a.have.split(',')):
            values[name] = 1
        if a.at:
            x, y = a.at.split(',')
            values.update(x=int(x), y=int(y), dir=0)
        for key, v in values.items():
            acts.append(array_set(programs, key, v))
        if a.at:
            acts.append(a_set(0, 2))            # the game's "a save was loaded" path places the player
        acts.append(act(-3, 2, [expr(22, e_int(a.level + 1))]))
        first += rows(lambda: c_global(CLOCK, 40), acts)
    if money_template is not None:
        # The clock is value Z of the player's detector (the game never uses it); the money counter shows a copy of
        # it taken at the very end of each tick. (A count kept in the counter itself runs one ahead in the original.)
        t, n, obj, lst = struct.unpack_from('<bbHh', money_template, 2)
        clock_obj = next((o for o in placed if names.get(o) == 'MainDetect'), None)
        if clock_obj is None:
            raise SystemExit('frame %d has no MainDetect to keep the clock on' % frame_no)
        holders = {clock_obj}
        probing = a.probe and (a.level is None or frame_no == a.level)
        if probing:
            holders.add(int(a.probe.split(':')[0]))
        lists = {}
        for prog in programs:
            for r in prog:
                for ac in split_row(r)[2]:
                    t2, n2, o2, l2 = struct.unpack_from('<bbHh', ac, 2)
                    if t2 == 2 and o2 in holders:
                        lists[o2] = l2
        missing = holders - set(lists)
        if missing:
            raise SystemExit('frame %d: no action on object(s) %s to copy' % (frame_no, sorted(missing)))
        zed = param(50, struct.pack('<HH', 25, 0))
        value = token_of(clock_obj, lists[clock_obj], 'Z')
        if probing and ':=' in a.probe:               # just the value, with no tick
            ob, letter = a.probe.split(':=')
            value = token_of(int(ob), lists[int(ob)], letter)
        elif probing and a.probe.endswith(':x'):        # just where the object is: its X, with no tick (the
            ob = int(a.probe.split(':')[0])           # counter stops at 9999), taken at the end of each tick
            value = struct.pack('<bBHHh', 2, 11, 8, ob, lists[ob])
        elif probing:                                 # 100 * tick + the probed value
            ob, letter = a.probe.split(':')
            mul, plus = struct.pack('<bBH', 0, 6, 4), struct.pack('<bBH', 0, 2, 4)
            value = value + mul + e_int(100) + plus + token_of(int(ob), lists[int(ob)], letter)
        first.insert(0, row([C_START()], [act(2, 31, [zed, expr(22, e_int(0))], obj=clock_obj, lst=lists[clock_obj])]))
        first.insert(n_start + 1, row([C_ALWAYS()], [act(2, 32, [zed, expr(22, e_int(1))], obj=clock_obj, lst=lists[clock_obj])]))
        programs[-1] = programs[-1] + [row([C_ALWAYS()], [act(7, 48, [expr(22, value)], obj=obj, lst=lst, deft=money_template[11])])]
        if a.copy_row and frame_no == a.level:
            before, line = map(int, a.copy_row.split(','))
            the_row = next(r for r in programs[0] if u16(r, 10) == line)
            programs[0].insert(next(k for k, r in enumerate(programs[0]) if u16(r, 10) == before), the_row)
        if a.constant and frame_no == a.level:
            put_constant(programs, a.constant)
        if a.group_x and frame_no == a.level:
            group_x(programs, a.group_x, clock_obj, lists[clock_obj])
        if a.edge and frame_no == a.level:           # after the trial rows above, before the undo below
            edge(programs, a.edge, clock_obj, lists[clock_obj], a.nudge and int(a.nudge))
        if a.restore and frame_no == a.level:
            put_constant(programs, a.restore)
        if a.snap and frame_no == a.level:
            snap(programs, a.snap, clock_obj, lists[clock_obj])
        if a.overlap_lab and frame_no == a.level:
            first += overlap_lab(programs, a.overlap_lab, clock_obj, lists[clock_obj])
    if 'rows' in a.only:
        programs[0] = first + programs[0]
    link_groups(programs)
    return build_events(head, programs, tail)


def group_x(programs, spec, detector, lst):
    line, group = map(int, spec.split(','))
    at = [k for k, r in enumerate(programs[0]) if u16(r, 10) == line]
    their = next(struct.unpack_from('<h', ac, 6)[0] for prog in programs for r in prog for ac in split_row(r)[2]
                 if struct.unpack_from('<bbH', ac, 2) == (2, 2, group))
    letter = param(50, struct.pack('<HH', ord('M') - ord('A'), 0))
    token = struct.pack('<bBHHh', 2, 11, 8, group, their) + struct.pack('<bBH', 0, 2, 4) + e_int(1000)
    programs[0].insert(at[0], row([C_ALWAYS()], [act(2, 31, [letter, expr(22, token)], obj=detector, lst=lst)]))


def snap(programs, spec, detector, lst):
    line, _, what = spec.partition(',')
    at = [k for k, r in enumerate(programs[0]) if u16(r, 10) == int(line)]
    if len(at) != 1:
        raise SystemExit('line %s: %d rows' % (line, len(at)))
    for prog in programs:
        for r in prog:
            for ac in split_row(r)[2]:
                t, n, obj, l2 = struct.unpack_from('<bbHh', ac, 2)
                if t == 2 and obj == detector and n in (2, 3):
                    letter = param(50, struct.pack('<HH', ord('M') - ord('A'), 0))
                    token = struct.pack('<bBHHh', 2, 1 if what == 'y' else 11, 8, detector, lst)
                    store = act(2, 31, [letter, expr(22, token)], obj=detector, lst=lst)
                    programs[0].insert(at[0], row([C_ALWAYS()], [store]))
                    return
    raise SystemExit('no way found to refer to the detector')


def edge(programs, spec, detector, lst, nudge=None):
    """Finds, with the original's own overlap test, where the other object's right side is at a point in the events."""
    before, line, lo, hi = map(int, spec.split(','))
    at = [k for k, r in enumerate(programs[0]) if u16(r, 10) == before]
    found = [c for r in programs[0] if u16(r, 10) == line for c in split_row(r)[1]
             if struct.unpack_from('<b', c, 3)[0] == -4 and struct.unpack_from('<h', c, 4)[0] == detector]
    setx = next((ac, params_of(ac, 12)[0]) for prog in programs for r in prog for ac in split_row(r)[2]
                if struct.unpack_from('<bbHh', ac, 2)[:3] == (2, 2, detector))
    if len(at) != 1 or len(found) != 1:
        raise SystemExit('edge: %d rows, %d conditions' % (len(at), len(found)))
    m = param(50, struct.pack('<HH', ord('M') - ord('A'), 0))
    n = param(50, struct.pack('<HH', ord('N') - ord('A'), 0))
    ptype = struct.unpack_from('<H', setx[1], 2)[0]
    goto = lambda tokens: act(2, 2, [expr(ptype, tokens)], obj=detector, lst=lst, deft=setx[0][11])
    here = struct.pack('<bBHHh', 2, 11, 8, detector, lst)
    new = [row([C_ALWAYS()], [act(2, 31, [n, expr(22, here)], obj=detector, lst=lst),
                              act(2, 31, [m, expr(22, e_int(0))], obj=detector, lst=lst)])]
    if nudge:
        source = next(split_row(r)[2][0] for r in programs[0] if u16(r, 10) == nudge)
        new.append(row([C_ALWAYS()], [goto(e_int(lo))]))
        new.append(row([found[0]], [source]))
    for x in range(lo, hi + 1):
        new.append(row([C_ALWAYS()], [goto(e_int(x))]))
        new.append(row([found[0]], [act(2, 32, [m, expr(22, e_int(1))], obj=detector, lst=lst)]))
    new.append(row([C_ALWAYS()], [goto(token_of(detector, lst, 'N'))]))
    programs[0][at[0]:at[0]] = new


def overlap_lab(programs, spec, detector, lst):
    """Asks the original itself whether the detector overlaps, with it put in exact places."""
    move = {}
    for prog in programs:
        for r in prog:
            for ac in split_row(r)[2]:
                t, n, obj, l2 = struct.unpack_from('<bbHh', ac, 2)
                if t == 2 and obj == detector and n in (2, 3) and n not in move:
                    move[n] = (ac, params_of(ac, 12)[0])
    letter = param(50, struct.pack('<HH', ord('M') - ord('A'), 0))
    def goto(n, v):
        ac, prm = move[n]
        return act(2, n, [expr(struct.unpack_from('<H', prm, 2)[0], e_int(v))], obj=detector, lst=lst, deft=ac[11])
    out = [row([c_global(CLOCK, 29)], [act(2, 31, [letter, expr(22, e_int(0))], obj=detector, lst=lst)])]
    for i, case in enumerate(spec.split(';')):
        parts = [int(v) for v in case.split(',')]
        x, y, line = parts[:3]
        if len(parts) > 3:                       # a chosen condition of that line (0 based), asked without any "not"
            c = next(split_row(r)[1][parts[3]] for r in programs[0] if u16(r, 10) == line)
            found = [c[:9] + bytes([c[9] & ~1]) + c[10:]]
        else:
            found = [c for r in programs[0] if u16(r, 10) == line for c in split_row(r)[1]
                     if struct.unpack_from('<b', c, 3)[0] == -4 and struct.unpack_from('<h', c, 4)[0] == detector]
        if len(found) != 1:
            raise SystemExit('line %d: %d overlap conditions' % (line, len(found)))
        if len(parts) > 4:                       # control: put it there on the tick before as well
            out.append(row([c_global(CLOCK, 29)], [goto(2, x), goto(3, y)]))
        out.append(row([c_global(CLOCK, 30)], [goto(2, x), goto(3, y)]))
        out.append(row([c_global(CLOCK, 30), found[0]], [act(2, 32, [letter, expr(22, e_int(1 << i))], obj=detector, lst=lst)]))
    return out


def put_constant(programs, spec):
    before, line, v = spec.split(',')
    before, line = int(before), int(line)
    source = next(split_row(r)[2][0] for r in programs[0] if u16(r, 10) == line)
    prm = params_of(source, 12)[0]
    target = struct.unpack_from('<H', source, 4)[0]
    if v.startswith('x+'):                       # the target's own X (as an expression) plus a number
        their = struct.unpack_from('<h', source, 6)[0]
        tokens = struct.pack('<bBHHh', 2, 11, 8, target, their) + struct.pack('<bBH', 0, 2, 4) + e_int(int(v[2:]))
    else:
        tokens = e_int(int(v))
    changed = act(*struct.unpack_from('<bb', source, 2), [expr(struct.unpack_from('<H', prm, 2)[0], tokens)],
                  obj=struct.unpack_from('<H', source, 4)[0], lst=struct.unpack_from('<h', source, 6)[0], deft=source[11])
    at = next(k for k, r in enumerate(programs[0]) if u16(r, 10) == before)
    programs[0].insert(at, row([C_ALWAYS()], [changed]))


def merge(r, extra):
    h, cs, as_ = split_row(r)
    return h, cs, as_ + extra


def array_set(programs, key, value):
    """AssArray "set value", with the object reference copied from one the title screen already has."""
    for prog in programs:
        for r in prog:
            for ac in split_row(r)[2]:
                t, n, obj, lst = struct.unpack_from('<bbHh', ac, 2)
                if t == 34 and n == 48:
                    return act(34, 48, [expr(45, e_str(key)), expr(22, e_int(value))], obj=obj, lst=lst, deft=ac[11])
    raise SystemExit('no array action found to copy')


if __name__ == '__main__':
    main()
