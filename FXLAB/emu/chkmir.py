# the halls of mirrors: every frame shown against fx_mirror.model (mode = argv[1])
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
from PIL import Image
from m68k import Machine
from syms import prg_syms
import fx_mirror as MI, fx_list
mode = int(sys.argv[1]) if len(sys.argv) > 1 else 0; NFR = int(sys.argv[2]) if len(sys.argv) > 2 else 14
k = [f['name'] for f in fx_list.FX].index(MI.NAMES[mode])
ref = MI.model(MI.MODE[mode][0], NFR, MI.MODE[mode][1])
data = open('../FXLAB.PRG', 'rb').read(); S = prg_syms(data)
M = Machine(); M.load_prg(data); poked = False; last = -1; bad = n = 0
while True:
    M.step()
    if M.icount % 300: continue
    if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], k); M.ww(M.text + S['skip'], 1); poked = True
    ft = M.rw(M.text + S['ft'])
    if poked and M.rw(M.text + S['fxi']) == k and ft != last and ft > 0:
        last = ft
        d = (M.screen_rgb()[0] != ref[ft - 1]); n += 1
        if d.any():
            bad += 1; ys, xs = np.nonzero(d); print('frame', ft - 1, 'diff', d.sum(), 'first', ys[0], xs[0], flush=True)
        if ft >= NFR:
            Image.fromarray(M.screen_rgb()[1]).resize((640, 400)).save('out/mir%d.png' % mode)
            Image.fromarray((ref[ft - 1] * 17).astype(np.uint8)).resize((640, 400)).save('out/mir%dref.png' % mode)
            break
print('mirror %d: checked %d bad %d' % (mode, n, bad))
