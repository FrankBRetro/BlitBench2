# the new wireframes, part argv[1] (0 knot, 1 rings, 2 spiked ball; each cleared each frame): the screen against fx_wire's model of the lines
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
from PIL import Image
from m68k import Machine
from syms import prg_syms
import fx_wire as Wl, fx_wire2 as W2, fx_list
k = [f['name'] for f in fx_list.FX].index('Wireframes: more shapes')
data = open('../FXLAB.PRG', 'rb').read(); S = prg_syms(data)
PART = int(sys.argv[1]) if len(sys.argv) > 1 else 0
M = Machine(); M.load_prg(data); poked = False; last = -1; bad = n = 0; part = None
while True:
    M.step()
    if M.icount % 300: continue
    if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], k); M.ww(M.text + S['skip'], 1); poked = True
    ft = M.rw(M.text + S['ft'])
    if poked and M.rw(M.text + S['fxi']) == k and ft != last and ft > 1:
        M.ww(M.text + S['w2force'], PART)
        last = ft; part = M.rw(M.text + S['w2part'])
        if part == PART and ft % 4 == 0 and ft > 4:
            P, L = W2.frame_lines(PART, ft - 1)
            d = (M.screen_rgb()[0] != Wl.model((P, L))).sum(); n += 1
            if d: bad += 1; print('frame', ft - 1, 'diff', d)
        if ft in (30, 34):
            Image.fromarray(M.screen_rgb()[1]).resize((640, 400)).save('out/w2_%d_%d.png' % (PART, ft))
        if n >= 6:
            Image.fromarray(M.screen_rgb()[1]).resize((640, 400)).save('out/w2_%d.png' % PART); break
        if ft > 350: break
print('wireframes 2: part', PART, 'checked', n, 'bad', bad)
