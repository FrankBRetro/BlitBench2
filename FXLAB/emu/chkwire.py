import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
from PIL import Image
from m68k import Machine
from syms import prg_syms
import fx_wire as Wm, fx_list
k = [f['name'] for f in fx_list.FX].index('Wireframe: smudge lines')
Fr = Wm.frames()
data = open('../FXLAB.PRG', 'rb').read(); S = prg_syms(data)
M = Machine(); M.load_prg(data); poked = False; last = -1; bad = 0; n = 0
while True:
    M.step()
    if M.icount % 300: continue
    if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], k); M.ww(M.text + S['skip'], 1); poked = True
    ft = M.rw(M.text + S['ft'])
    if poked and M.rw(M.text + S['fxi']) == k and ft != last and ft > 0:
        last = ft
        if (ft - 1) % 9 == 0 and ft < 190:
            d = (M.screen_rgb()[0] != Wm.model(Fr[(ft - 1) % Wm.NF])).sum(); n += 1
            if d: bad += 1; print('frame', ft - 1, 'diff', d)
        if ft > 402 and (ft - 1) % 9 == 0:                         # (mode 2: as mode 0, the palette fading)
            d = (M.screen_rgb()[0] != Wm.model(Fr[(ft - 1) % Wm.NF])).sum(); n += 1
            if d: bad += 1; print('mode 2 frame', ft - 1, 'diff', d)
        for sh in (30, 260, 500):
            if ft == sh: Image.fromarray(M.screen_rgb()[1]).resize((640, 400)).save('out/wire%d.png' % sh)
        if ft > 500: break
print('wire: checked', n, 'bad', bad)
