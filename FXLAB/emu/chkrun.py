# The halftone sprite screens' tests (the runner), each against its model at a level held, and each frame's cost:
# the blitter's bus accesses and the CPU's in the screens' code (4 cycles each, plus the shifts' and indexed LEAs'
# extra cycles; the opcode fetches counted too). Usage: python3 chkrun.py screen test level [frames]   (screen 1: Halftone sprites; 2: masked)
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
import m68k
from m68k import Machine
from syms import prg_syms
import fx_hsprite as HS, fx_hsmask as HM, fx_list
from PIL import Image
SCR, TEST, LEV = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]); N = int(sys.argv[4]) if len(sys.argv) > 4 else 3
P = 'fxr%d' % SCR
K = [i for i, f in enumerate(fx_list.FX) if f['init'] == ('fxhs_init' if SCR == 1 else 'fxhm_init')][0]
data = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'FXLAB.PRG'), 'rb').read(); S = prg_syms(data)
C = dict(blt=0, cpu=0, extra=0)
_run = m68k.Blitter.run
def run(b):
    r = b.r
    if r['yc']:
        lop = r['op'] & 15; hop = r['hop'] & 3
        src = lop not in (0, 5, 10, 15) and hop & 2
        dst = lop not in (0, 3, 12, 15)
        em = r['em1'] != 0xffff or r['em3'] != 0xffff
        xc = r['xc'] or 65536
        C['blt'] += xc * r['yc'] * (1 + (1 if dst else 0) + (1 if src else 0)) + (2 * r['yc'] if em and not dst else 0)
        if src and r['skew'] & 0x80: C['blt'] += r['yc']
    c = b.m.count; b.m.count = False
    try: return _run(b)
    finally: b.m.count = c
m68k.Blitter.run = run
late = [v for k, v in S.items() if k.split('_')[0] in ('fxhs', 'fxhm', 'fxhn', 'fxr1', 'fxr2') and '_' in k]
lo, hi = min(late), max(late) + 0x3000
M = Machine(); M.load_prg(data)
for nm in ('rw', 'ww', 'rb', 'wb'):
    f = getattr(Machine, nm)
    def w(s, *a, _f=f):
        if s.count: C['cpu'] += 1
        return _f(s, *a)
    setattr(Machine, nm, w)
Machine.count = False
_ex = Machine.exec
def ex(s, op, pc0):
    s.count = lo <= pc0 - M.text < hi
    if s.count:
        C['cpu'] += 1                                   # (the opcode's fetch: read before this hook runs)
        if op & 0xf020 == 0xe020 and op & 0xc0 != 0xc0:
            n = s.D[(op >> 9) & 7] & 63; C['extra'] += 2 * n + (4 if op & 0xc0 == 0x80 else 2)
        if op & 0xf1f8 == 0x41f0: C['extra'] += 2
        if op & 0xf0f8 == 0x50c8: C['extra'] += 2
        if op & 0xf1c0 in (0xc0c0, 0xc1c0): C['extra'] += 38
        if op & 0xf1c0 in (0x80c0, 0x81c0): C['extra'] += 140
    r = _ex(s, op, pc0); s.count = False; return r
Machine.exec = ex

# ---- the models
def bits(v, w): return [(v >> (w - 1 - b)) & 1 for b in range(w)]
def lists(t, per, L, stride):
    R, l = LEV // L, LEV % L
    out = [(t + r * stride) % per for r in range(R)]
    return [(f, L - 1) for f in out] + [((t + R * stride) % per, l)]
def model1(t):
    st, ca, cl, dr, li, nm, per, L, stride, off = HS.TESTS[TEST]
    fn, rows, W = {'fxhsBt': (HS.bullets, HS.STAR, 16), 'fxhsSt': (HS.swarm, HS.WASP, 16), 'fxhsGt': (HS.big, HS.BIG, 32)}[li]
    p3 = np.zeros((192, 320), bool); n = 0
    for f, lev in lists(t, per, L, stride):
        for x, y, fr, lv in fn(f):
            if lv > lev: continue
            n += 1
            for r, v in enumerate(rows[fr]):
                ww = min(W, 320 - x); p3[y + r, x:x + ww] |= np.array(bits(v, W)[:ww], bool)
    return HS.BG.astype(np.int32) | (p3.astype(np.int32) << 3), n
def model2(t):
    st, ca, cl, dr, li, nm, per, L, stride, off = HM.TESTS[TEST]
    big = li == 'fxhnt'; cpu = 'CPU' in nm
    vi = HM.VORD[(TEST // 2) % 4]
    V = HM.VAR64[(TEST // 2) % 4] if big else HM.VAR[vi]
    W = 64 if big else 16; B = 4 - V['n']
    pl = np.zeros((4, 192, 320), bool)
    for p in range(V['nb']): pl[p] = ((V['bg'] >> p) & 1).astype(bool)
    def mrows(f): return HM.MASK64 if big else HM.MASK[f]
    def prows(f, p): return HM.plane_rows64(V, p) if big else HM.plane_rows(V, f, p)
    def img(rows): return np.array([bits(v, W) for v in rows], bool)
    n = 0
    for fl, lev in lists(t, per, L, stride):
        items = HM.bees64(fl) if big else HM.bees(fl)
        bk = {}
        for x, y, fr, lv in items:
            if lv <= lev: bk.setdefault(fr * 16 + (x & 15), []).append((lv, y * 160 + (x >> 4) * 8, x, y, fr))
        for b in sorted(bk):
            es = sorted(bk[b]); n += len(es)
            def mask(e):
                _, _, x, y, fr = e; m = img(mrows(fr))
                for p in ((0, 1) if V.get('one') else range(B, 4)): pl[p, y:y + W, x:x + W] &= ~m
                if V.get('one'):
                    for p in (2, 3): pl[p, y:y + W, x:x + W] |= m
            def plane(e, p):
                _, _, x, y, fr = e; pl[p, y:y + W, x:x + W] |= img(prows(fr, p))
            if V.get('one'):
                for e in es: mask(e)
            elif cpu:
                for e in es:
                    mask(e)
                    for p in range(B, 4): plane(e, p)
            else:
                for e in es: mask(e)
                for p in range(B, 4):
                    for e in es: plane(e, p)
    ix = np.zeros((192, 320), np.int32)
    for p in range(4): ix |= pl[p].astype(np.int32) << p
    return ix, n
model = model1 if SCR == 1 else model2

poked = False; last = -1; bad = checked = 0; rows = []
os.makedirs('out', exist_ok=True)
while True:
    M.step()
    if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], K); M.ww(M.text + S['skip'], 1); poked = True
    if not poked or M.rw(M.text + S['fxi']) != K: continue
    ft = M.rw(M.text + S['ft'])
    if ft != last:
        if last >= 4:
            ix = M.screen_rgb()[0][:192]
            exp, n = model(ft - 1)
            d = int((ix != exp).sum()); bad += d > 0; checked += 1
            us = (4 * (C['blt'] + C['cpu']) + C['extra']) / 8.0106
            cn = M.rw(M.text + S[P + '_cl'])
            rows.append((n, us))
            print('frame %3d: %4d sprites (counted %4d) blt %6d cpu %6d extra %6d: %7.0f us %s' %
                  (ft - 1, n, cn, C['blt'], C['cpu'], C['extra'], us, 'OK' if not d else 'diff %d' % d), flush=True)
        for k in C: C[k] = 0
        M.ww(M.text + S[P + '_ti'], TEST); M.ww(M.text + S[P + '_lv'], LEV); M.ww(M.text + S[P + '_fa'], 0)
        last = ft
        if ft - 4 >= N:
            Image.fromarray(M.screen_rgb()[1]).resize((640, 400), Image.NEAREST).save('out/run%d_%d_%d.png' % (SCR, TEST, LEV)); break
n = np.mean([r[0] for r in rows]); us = np.mean([r[1] for r in rows])
print('screen %d test %d level %d: %d frames checked, %d differ; %.1f sprites, %.0f us a frame' % (SCR, TEST, LEV, checked, bad, n, us))
