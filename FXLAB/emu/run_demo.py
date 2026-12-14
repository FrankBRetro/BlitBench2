# FXLAB in the m68k.py model: effect k's page and frames as PNGs.  run_demo.py PRG k out [frames...]
import sys, os
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))  # (LINES's m68k model)
import numpy as np
from PIL import Image
from m68k import Machine, BusError, AddrError, CPUException, Exit
from syms import prg_syms
prg, k, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
fr = [int(x) for x in sys.argv[4:]] or [10, 100, 300]
os.makedirs(out, exist_ok=True)
data = open(prg, 'rb').read(); S = prg_syms(data)
M = Machine(); M.load_prg(data)
def shot(name):
    Image.fromarray(M.screen_rgb()[1]).resize((640, 400), Image.NEAREST).save('%s/%s.png' % (out, name))
def var(n): return M.rw(M.text + S[n])
poked = False; done = set(); t0 = None
try:
    while True:
        M.step()
        if M.icount % 2000: continue
        if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], k); M.ww(M.text + S['skip'], 1); poked = True
        if poked and var('fxi') == k and var('ft') > 0 and t0 is None: t0 = M.vbls
        if t0 is not None:
            f = var('ft')
            for x in fr:
                if f >= x and x not in done: done.add(x); shot('fx%02d_%03d' % (k, x)); print('frame', x, 'vbls', M.vbls, 'blits', M.blt.blits, flush=True)
            if len(done) == len(fr): break
        if M.vbls > 4000: print('timeout'); break
except (BusError, AddrError, CPUException, Exit) as e:
    print('STOP', e, hex(M.pc - M.text))
