import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
from PIL import Image
from m68k import Machine
from syms import prg_syms
import fx_roto as R, fx_list
k = [f['name'] for f in fx_list.FX].index('Roto-zoomer from skewed stripes')
P = R.params()
data = open('../FXLAB.PRG', 'rb').read(); S = prg_syms(data)
M = Machine(); M.load_prg(data); poked = False; last = -1; bad = 0; n = 0
while True:
    M.step()
    if M.icount % 300: continue
    if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], k); M.ww(M.text + S['skip'], 1); poked = True
    ft = M.rw(M.text + S['ft'])
    if poked and M.rw(M.text + S['fxi']) == k and ft != last and ft > 0:
        last = ft
        if (ft - 1) % 9 == 0:
            d = (M.screen_rgb()[0] != R.model(P[(ft - 1) % R.NF])).sum(); n += 1
            if d: bad += 1; print('frame', ft - 1, 'diff', d)
        if ft == 30: Image.fromarray(M.screen_rgb()[1]).resize((640, 400)).save('out/roto.png')
        if ft > 60: break
print('roto: checked', n, 'bad', bad)
