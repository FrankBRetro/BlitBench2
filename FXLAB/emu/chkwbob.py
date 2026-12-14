# wireframe shade bobs: every checked frame against fx_wbob.model (both parts)
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
from PIL import Image
from m68k import Machine
from syms import prg_syms
import fx_wbob as Wb, fx_list
k = [f['name'] for f in fx_list.FX].index('Wireframe shade bobs')
NFR = Wb.SW + 50
ref = Wb.model(NFR)
data = open('../FXLAB.PRG', 'rb').read(); S = prg_syms(data)
M = Machine(); M.load_prg(data); poked = False; last = -1; bad = 0; n = 0; i0 = None
while True:
    M.step()
    if M.icount % 300: continue
    if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], k); M.ww(M.text + S['skip'], 1); poked = True
    ft = M.rw(M.text + S['ft'])
    if poked and M.rw(M.text + S['fxi']) == k and ft != last and ft > 0:
        if i0 is None: i0 = M.icount
        last = ft
        if ft != Wb.SW and ft % 3 == 0 or ft in (Wb.SW + 1, Wb.SW + 2, 2 * Wb.NA + 1, 2 * Wb.NA + 2):
            d = (M.screen_rgb()[0] != ref[ft - 1]).sum(); n += 1
            if d: bad += 1; print('frame', ft - 1, 'diff', d)
        for sh in (60, Wb.SW + 40):
            if ft == sh: Image.fromarray(M.screen_rgb()[1]).resize((640, 400)).save('out/wbob%d.png' % sh)
        if ft == 60: print('instructions a frame (part 1):', (M.icount - i0) // 59)
        if ft == Wb.SW + 2: i1 = M.icount
        if ft == Wb.SW + 42: print('instructions a frame (part 2):', (M.icount - i1) // 40)
        if ft >= NFR: break
print('wbob: checked', n, 'bad', bad)
