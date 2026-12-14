"""HAMLAB in the Amiga model (amodel: the 68000 and the blitter): the set-up, then each effect's frames - the
screens' planes and the copper lists' values checked against ref.py exactly.  t_ham.py [aga] [frames] [effects...]"""
import sys, os, re, subprocess
import numpy as np
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
sys.path.insert(0, '/home/claude/lines/amiga'); sys.path.insert(0, os.path.join(here, '..', '..', 'LINES', 'amiga'))
import amodel
amodel.CHIP = 0x200000
amodel.ABlitter.ptr = lambda s, off: ((s.r(off) << 16) | s.r(off + 2)) & 0x1ffffe
from amodel import AMachine
from hamcfg import *
import gen_ham, ref
import shutil
RMAC = os.environ.get('RMAC') or shutil.which('rmac') or '/tmp/rmacb/rmac/rmac'
aga = len(sys.argv) > 1 and sys.argv[1] == 'aga'
NFR = int(sys.argv[2]) if len(sys.argv) > 2 else 4
EFFS = [int(x) for x in sys.argv[3:]] or [0, 1, 2, 3, 4]
c = Cfg(aga)
ORG = amodel.SLOWBASE
src, MEMSIZE, lay = gen_ham.source(c, ORG)
open('/tmp/t_ham%d.s' % aga, 'w').write(src)
r = subprocess.run([RMAC, '-fr', '-o', '/tmp/t_ham%d.bin' % aga, '-l*/tmp/t_ham%d.lst' % aga, '/tmp/t_ham%d.s' % aga], capture_output=True, text=True)
assert not r.returncode and 'rror' not in r.stdout + r.stderr, r.stdout + r.stderr
S = {}
for ln in open('/tmp/t_ham%d.lst' % aga, errors='replace'):
    for nm, v, t in re.findall(r'(\S+) ([0-9A-F]{16})  ([tadb])', ln): S[nm] = int(v, 16) + (ORG if t == 't' else 0)
M = AMachine(); b = open('/tmp/t_ham%d.bin' % aga, 'rb').read()
M.mem[M.tr(ORG):M.tr(ORG) + len(b)] = b
MEM = 0x10000
RING = (MEM + MEMSIZE + 0x1000) & ~7
def call(label, limit=400_000_000):
    M.A[7] = MEM - 0x100; M.push(0x1e00); M.pc = S[label]; n = 0
    while M.pc != 0x1e00:
        M.step(); n += 1
        if n > limit: raise RuntimeError('runaway in %s at %x' % (label, M.pc))
    return n
M.wl(S['mem'], MEM)
print('hl_init', call('hl_init'))
rd = S['ringdat'] - ORG; nr = sum(1 for p, d in ring_planes(c) if d is not None)
M.mem[RING:RING + nr * c.RINGB] = b[rd:rd + nr * c.RINGB]
RING = M.rl(S['poolp'])
# the alignment (FMODE 3 needs every plane pointer and modulo a multiple of 8)
bad = 0
for nm in ('scrs', 'copls'):
    for k in range(2):
        v = M.rl(S[nm] + 4 * k)
        if nm == 'scrs' and v % 8: bad += 1; print('unaligned', nm, hex(v))
if RING % 8: bad += 1
if (c.ROWB - c.PW) % 8 and aga: bad += 1
if (80 - c.FETCH) % 8 and aga: bad += 1
if c.PW % 8 and aga: bad += 1
print('alignment', 'OK' if not bad else 'BAD')

def planes(base):
    raw = np.frombuffer(bytes(M.mem[M.tr(base):M.tr(base) + c.SCRB]), np.uint8).reshape(200, c.NP, c.PW)
    marg = raw[:, :, :c.MARG].any()
    return np.unpackbits(raw[:, :, c.MARG:], axis=2).transpose(1, 0, 2).astype(bool), marg
def cw(addr):
    return M.rw(addr)
St = ref.State(c)
allok = True
CHECK = os.environ.get('CHECK', '1') != '0'
for eff in (EFFS if CHECK else []):
    M.D[0] = eff; call('eff_init'); St.effect_init(eff)
    if eff == 5 and os.environ.get('BOBS'):             # (a fixed count: many at once, overlapping)
        n = int(os.environ['BOBS']); M.ww(S['nbob'], n); M.ww(S['frozen'], 1); St.nbob = n; St.frozen = True
    worst = 0
    for f in range(NFR):
        bf = M.rw(S['buf']); ft = M.rw(S['ft'])
        vb = 9 if (eff in (5, 6) and f == NFR - 3) else 1        # (a slow frame: the trail goes one back, then stays)
        if eff in (5, 6): M.ww(S['vbs'], vb)
        n = call('do_frame')
        St.frame(eff, ft, bf, vbs=vb)
        cop = M.rl(S['copms' if eff in (3, 5, 6) else 'copls'] + 4 * bf)
        msg = []
        if eff in (5, 6):
            got, marg = planes(M.rl(S['scrs'] + 4 * bf))
            d = int((got != St.scr[bf]).sum())
            if d:
                p, y, x = [int(v[0]) for v in np.nonzero(got != St.scr[bf])]
                msg.append('%d bits differ (first plane %d row %d x %d)' % (d, p, y, x))
            if marg: msg.append('margin written')
            pal = [rgbw(c, [0, 0, 0])] * (c.NCOL - 1) + [rgbw(c, [15] * 3 if not aga else [255] * 3)]; cb = 0
            for i in range(c.NCOL):
                g = (cw(cop + lay['pal'][(i, 0)]), cw(cop + lay['pal'][(i, 1)])) if aga else cw(cop + lay['pal'][(i, 0)])
                if g != pal[i]: cb += 1
            if cw(cop + lay['mod1']) != c.ROWB - c.PW or cw(cop + lay['ptr']) << 16 | cw(cop + lay['ptr'] + 4) != M.rl(S['scrs'] + 4 * bf): cb += 1
            if cb: msg.append('%d copper values differ' % cb)
            msg_n = 'bobs %d' % M.rw(S['nbob'])
            if (eff == 5 or ft >= sp2(c)) and M.rw(S['nbob']) != St.nbob: msg.append('nbob %d, want %d' % (M.rw(S['nbob']), St.nbob))
        elif eff != 3:
            got, marg = planes(M.rl(S['scrs'] + 4 * bf))
            d = int((got != St.scr[bf]).sum())
            if d:
                p, y, x = [int(v[0]) for v in np.nonzero(got != St.scr[bf])]
                msg.append('%d bits differ (first plane %d row %d x %d)' % (d, p, y, x))
            if marg: msg.append('margin written')
            cb = 0
            for y in range(200):
                e = cop + lay['lines'] + y * c.LE
                if eff == 4 and cw(e + 6) != St.cop[bf]['con1'][y]: cb += 1
                for k in range(1, 5):
                    want = St.cop[bf]['col'][y][k]
                    if want is None: continue
                    pos = gen_ham.colpos(c, k)
                    got_ = (cw(e + pos[0]), cw(e + pos[1])) if aga else cw(e + pos[0])
                    if got_ != want: cb += 1
            if cb: msg.append('%d copper values differ' % cb)
        else:
            ax, ay, bx, by = moire_pos(ft); Sc = c.SCROLL; cb = 0
            def win(x, y):
                bb = (x + Sc - 1) // Sc - 1; s = (bb + 1) * Sc - x
                return y * 80 + bb * (Sc // 8), s
            (oa, sa), (ob, sb) = win(ax, ay), win(bx, by)
            idx = 0
            for M_, off in ((c.AMAP, oa), (c.BMAP, ob)):
                for p, bit in sorted(M_.items()):
                    if bit is None: want = M.rl(S['onesp'])
                    else: want = RING + idx * c.RINGB + off; idx += 1
                    gotp = cw(cop + lay['ptr'] + 8 * p) << 16 | cw(cop + lay['ptr'] + 8 * p + 4)
                    if gotp != want: cb += 1
            con1 = cw(cop + lay['con1'])
            if aga: want = (sa & 15) | (sa >> 4) << 10 | (sb & 15) << 4 | (sb >> 4) << 14
            else: want = sa | sb << 4
            if con1 != want: cb += 1; msg.append('BPLCON1 %04x want %04x' % (con1, want))
            P = paltab(c)
            for i in range(c.NCOL):
                w = P[(i * (256 // c.NCOL) + ft * 2) & 255]
                if aga: g = (cw(cop + lay['pal'][(i, 0)]), cw(cop + lay['pal'][(i, 1)]))
                else: g = cw(cop + lay['pal'][(i, 0)])
                if g != w: cb += 1
            if cw(cop + lay['mod1']) != 80 - c.FETCH: cb += 1
            # the windows as the display fetches them: each group's planes from its pointer, the scroll
            if cb: msg.append('%d moire copper values differ' % cb)
        print('effect %d frame %d: %8d instructions %s%s' % (eff, ft, n, '; '.join(msg) or 'OK', ('  (bobs %d)' % St.nbob) if eff in (5, 6) else ''), flush=True)
        if msg: allok = False
        call('swapbuf')
print('ALL OK' if allok else 'DIFFERENCES')

# pictures: what the program would show, frame by frame (the copper list run on the model's memory)
if os.environ.get('SHOW'):
    import display
    from PIL import Image
    for eff in EFFS:
        M.D[0] = eff; call('eff_init'); ims = []
        if eff == 5 and os.environ.get('BOBS'): M.ww(S['nbob'], int(os.environ['BOBS'])); M.ww(S['frozen'], 1)
        if eff in (5, 6): M.ww(S['vbs'], 1)
        for f in range(NFR):
            bf = M.rw(S['buf']); call('do_frame')
            cop = M.rl(S['copms' if eff in (3, 5, 6) else 'copls'] + 4 * bf)
            ims.append(Image.fromarray(display.run(c, M.rw, cop)).resize((640, 400), Image.NEAREST))
            call('swapbuf')
        ims[-1].save('/tmp/hl%d_%d.png' % (aga, eff))
        if len(ims) > 1: ims[0].save('/tmp/hl%d_%d.gif' % (aga, eff), save_all=True, append_images=ims[1:], duration=40, loop=0)
        print('shown', eff, flush=True)
