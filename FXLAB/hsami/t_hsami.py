"""HSAMI in LINES's Amiga model (amodel: the 68000 and the blitter): a test at a level held, frame by frame, against the
models of FXLAB's halftone sprite tests (the same frames; the A500's planes separate). Also the frame's work: the
blitter's words (each channel's) and the CPU's bus accesses in the program.
t_hsami.py test level [frames]   (SHOW=1: a PNG of the last frame to /tmp/hsami)"""
import sys, os, re, subprocess
import numpy as np
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here); sys.path.insert(0, os.path.join(here, '..'))
for p in (os.path.join(here, '..', '..', 'amiga'), '/home/claude/blitbench2/amiga', '/home/claude/lines/amiga'): sys.path.insert(0, p)
import amodel
amodel.CHIP = 0x200000
amodel.ABlitter.ptr = lambda s, off: ((s.r(off) << 16) | s.r(off + 2)) & 0x1ffffe
from amodel import AMachine
import hs_ami as A, fx_hsprite as HS, fx_hsmask as HM
RMAC = os.environ.get('RMAC') or '/tmp/rmacb/rmac/rmac'
TEST, LEV = int(sys.argv[1]), int(sys.argv[2]); NF = int(sys.argv[3]) if len(sys.argv) > 3 else 3
ORG, MEM, COPMEM = 0x140000, 0x10000, 0x40000      # (the copper lists: 2 x 192K to $A0000)
bdir = os.path.join(here, 'build'); os.makedirs(bdir, exist_ok=True)
src = os.path.join(bdir, 't_hsami_%d.s' % os.getpid()); out = src[:-2] + '.bin'
open(src, 'w').write(A.source(ORG))
r = subprocess.run([RMAC, '-fr', '-o', out, '-l*' + out + '.lst', src], capture_output=True, text=True)
assert not r.returncode and 'rror' not in r.stdout + r.stderr, r.stdout + r.stderr
S = {}
for ln in open(out + '.lst', errors='replace'):
    for nm, v, t in re.findall(r'(\S+) ([0-9A-F]{16})  ([tadb])', ln): S[nm] = int(v, 16) + (ORG if t == 't' else 0)
if S['start'] < ORG: S = {k: v + ORG for k, v in S.items()}
M = AMachine(); b = open(out, 'rb').read()
M.mem[M.tr(ORG):M.tr(ORG) + len(b)] = b
W = dict(blt=0, cpu=0)
_run = amodel.ABlitter.run
def run(bl):
    con0 = bl.r(0x40); sz = bl.r(0x58); h, w = (sz >> 6) or 1024, (sz & 63) or 64
    W['blt'] += h * w * max(1, bin(con0 & 0xf00).count('1'))      # (words a channel: A, B, C, D each a bus slot)
    if not bl.r(0x42) & 1:
        for use, off, nm in ((0x800, 0x50, 'A'), (0x400, 0x4c, 'B'), (0x200, 0x48, 'C'), (0x100, 0x54, 'D')):
            p = bl.ptr(off)
            if con0 & use and S['start'] <= p < S['hk_1_chip']: raise RuntimeError('the blitter reads %s from $%x: not chip' % (nm, p))
    return _run(bl)
amodel.ABlitter.run = run
count = [False]
for nm in ('rw', 'ww', 'rb', 'wb'):
    f = getattr(AMachine, nm)
    def wrap(s, *a, _f=f):
        if count[0]: W['cpu'] += 1
        return _f(s, *a)
    setattr(AMachine, nm, wrap)
def call(label, limit=400_000_000):
    M.A[7] = MEM - 0x100; M.push(0x1e00); M.pc = S[label]; n = 0
    while M.pc != 0x1e00:
        M.step(); n += 1
        if n > limit: raise RuntimeError('runaway in %s at %x' % (label, M.pc))
    return n
M.wl(S['mem'], MEM); M.wl(S['copmem'], COPMEM); call('hs_init')
# the copper: a list run at once when started (the blitter is instantaneous here): MOVEs written, WAITs passed, a
# MOVE to COPJMP2 jumps to COP2LC; INTREQ's set/clear kept in INTREQR (the flip's VERTB always there)
def copper(a, limit=400000):
    n = 0
    while n < limit:
        w1, w2 = M.rw(a), M.rw(a + 2); a += 4; n += 1
        if w1 & 1:
            if w1 == 0xffff and w2 == 0xfffe: return n
            continue
        reg = w1 & 0x1fe
        if reg == 0x8a: a = (M.custom.get(0x84, 0) << 16) | M.custom.get(0x86, 0); continue
        M.ww(0xdff000 + reg, w2)
    raise RuntimeError('copper: runaway')
_ww = AMachine.ww
def ww(s_, a, v):
    if a == 0xdff09c:
        cur = s_.custom.get(0x1e, 0)
        s_.custom[0x1e] = (cur | (v & 0x7fff)) if v & 0x8000 else (cur & ~v & 0x7fff) | 0x20
        return
    if a == 0xdff08a: return copper((s_.custom.get(0x84, 0) << 16) | s_.custom.get(0x86, 0))
    return _ww(s_, a, v)
AMachine.ww = ww
M.custom[0x1e] = 0x20
def planes(base):
    raw = np.frombuffer(bytes(M.mem[M.tr(base):M.tr(base) + 32000]), np.uint8).reshape(4, 200, 40)
    return np.unpackbits(raw, axis=2)[:, :192, :].astype(bool)
def bits(v, w): return [(v >> (w - 1 - k)) & 1 for k in range(w)]
def lists(t, per, L, stride):
    R, l = LEV // L, LEV % L
    return [((t + r * stride) % per, L - 1) for r in range(R)] + [((t + R * stride) % per, l)]
def model(t):
    st, ca, cl, dr, li, nm, per, L, stride, off = A.TESTS[TEST]
    pl = np.zeros((4, 192, 320), bool); n = 0
    meta = A.META[TEST]
    if meta['kind'] != 'M':
        fn, rows, Wd = {'amBt': (HS.bullets, HS.STAR, 16), 'amSt': (HS.swarm, HS.WASP, 16), 'amGt': (HS.big, HS.BIG, 32)}[li]
        for p in range(3): pl[p] = ((HS.BG >> p) & 1).astype(bool)
        for f, lev in lists(t, per, L, stride):
            for x, y, fr, lv in fn(f):
                if lv > lev: continue
                n += 1
                for r, v in enumerate(rows[fr]):
                    ww = min(Wd, 320 - x); pl[3, y + r, x:x + ww] |= np.array(bits(v, Wd)[:ww], bool)
        return pl, n
    big = meta['sz'] == 64; k = meta['k']; vi = meta['vi']
    V = HM.VAR64[k] if big else HM.VAR[vi]; Wd = 64 if big else 16; B = 4 - V['n']
    for p in range(V['nb']): pl[p] = ((V['bg'] >> p) & 1).astype(bool)
    img = lambda rows: np.array([bits(v, Wd) for v in rows], bool)
    for fl, lev in lists(t, per, L, stride):
        items = HM.bees64(fl) if big else HM.bees(fl)
        bk = {}
        for x, y, fr, lv in items:
            if lv <= lev: bk.setdefault(fr * 16 + (x & 15), []).append((lv, y * 160 + (x >> 4) * 8, x, y, fr))
        for b_ in sorted(bk):
            for _, _, x, y, fr in sorted(bk[b_]):
                n += 1
                m = img(HM.MASK64 if big else HM.MASK[fr])
                if V.get('one'):
                    for p in (0, 1): pl[p, y:y + Wd, x:x + Wd] &= ~m
                    for p in (2, 3): pl[p, y:y + Wd, x:x + Wd] |= m
                    continue
                for p in range(B, 4):
                    d = img(HM.plane_rows64(V, p) if big else HM.plane_rows(V, fr, p))
                    pl[p, y:y + Wd, x:x + Wd] = (pl[p, y:y + Wd, x:x + Wd] & ~m) | d
    return pl, n
ok = True; tod = 0
for f in range(NF + 2):
    M.ww(S['ti'], TEST); M.ww(S['lv'], LEV); M.ww(S['fa'], 0)
    tod += 1
    for a_, sh in ((0xbfe801, 0), (0xbfe901, 8), (0xbfea01, 16)): M.custom[('cia', a_)] = (tod >> sh) & 0xff
    t = M.rw(S['t']); W['blt'] = W['cpu'] = 0; count[0] = True
    n = call('do_frame'); count[0] = False
    got = planes(M.rl(S['drawscr']))
    if f >= 2:
        want, nn = model(t)
        d = int((got != want).sum()); ok &= d == 0
        cn = M.rw(S['amcn'])
        print('frame %d (t %d): %d sprites (counted %d), blitter %d words, CPU %d accesses, %d instructions: %s' %
              (f, t, nn, cn, W['blt'], W['cpu'], n, 'OK' if not d else '%d pixels differ' % d), flush=True)
    # the flip (its wait passed at once), then the vertical blank: the copper from its display list
    call('flip')
    copper((M.custom.get(0x80, 0) << 16) | M.custom.get(0x82, 0))
if os.environ.get('SHOW'):
    from PIL import Image
    os.makedirs('/tmp/hsami', exist_ok=True)
    pal = [M.rw(S['copc0'] + 4 * i + 2) for i in range(16)]
    P = np.array([[(w >> s_ & 15) * 17 for s_ in (8, 4, 0)] for w in pal], np.uint8)
    ix = sum(got[p].astype(np.uint8) << p for p in range(4))
    Image.fromarray(P[ix]).resize((640, 384), Image.NEAREST).save('/tmp/hsami/t%d_%d.png' % (TEST, LEV))
print('test %d (%s) level %d: %s' % (TEST, A.TESTS[TEST][5], LEV, 'OK' if ok else 'DIFFERENCES'))
