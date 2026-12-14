# LINES scene 6: the CPU version (fill k + NB) against the blitter's (fill k): the frames drawn, pixel for pixel
import sys, os, time; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'FXLAB')); sys.path.insert(0, os.path.join(HERE, '..', 'FXLAB'))
import numpy as np
from m68k import Machine, BusError, AddrError, CPUException
from syms import prg_syms
import gen_fx
k = int(sys.argv[1]); NFR = int(sys.argv[2]) if len(sys.argv) > 2 else 6
data = open(os.path.join(HERE, '..', 'BLTBNCH2.PRG'), 'rb').read(); S = prg_syms(data)
def run(fill):
    M = Machine(); M.load_prg(data); poked = False; last = -1; fr = []; t0 = time.time(); ic = 0
    while True:
        M.step()
        if M.icount % 300: continue
        if not poked and M.vbls >= 3:
            M.ww(M.text + S['scene'], 6); M.ww(M.text + S['fill'], fill); M.ww(M.text + S['fx_cur'], 0xffff); poked = True
        if not poked: continue
        ft = M.rw(M.text + S['ft'])
        if ft == 1 and last < 1: ic = M.icount
        if ft != last and ft > 0 and M.rw(M.text + S['fx_cur']) == fill:
            last = ft
            a = M.rl(M.text + S['drawscr']); fr.append(bytes(M.mem[a + 24 * 160:a + 32000]))
            if ft >= NFR: return fr, (M.icount - ic) / max(1, ft - 1), time.time() - t0
fb, ib, tb = run(k); fc, icc, tc = run(k + gen_fx.NB)
bad = sum(1 for a, b in zip(fb, fc) if a != b)
for f, (a, b) in enumerate(zip(fb, fc)):
    if a != b:
        d = np.frombuffer(a, np.uint8) != np.frombuffer(b, np.uint8); print('  frame', f, 'bytes differ', int(d.sum()), 'first at', int(np.argmax(d))); break
print('%2d %-24s frames %d bad %d   instructions a frame: blitter %.0f, CPU %.0f' % (k, gen_fx.SHORT[k], len(fb), bad, ib, icc))
