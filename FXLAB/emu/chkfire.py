import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
from PIL import Image
from m68k import Machine
from syms import prg_syms
import fx_fire as FF, fx_list
NAME = sys.argv[1] if len(sys.argv) > 1 else 'Fire: blitter arithmetic'; OBJ = (2 if 'pass2' in sys.argv else 1) if NAME != 'Fire: blitter arithmetic' else 0
k = [f['name'] for f in fx_list.FX].index(NAME)
data = open('../FXLAB.PRG', 'rb').read(); S = prg_syms(data)
M = Machine(); M.load_prg(data); poked = False
while True:
    M.step()
    if M.icount % 200: continue
    if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], k); M.ww(M.text + S['skip'], 1); poked = True; M.ww(M.text + S['pass'], 1 if OBJ == 2 else 0)
    if poked and M.rw(M.text + S['fxi']) == k and M.rw(M.text + S['ft']) >= 40 and M.rw(M.text + S['fireobj']) == OBJ: break
n = M.rw(M.text + S['ft'])
ref = FF.model(n, OBJ)
cur = 'G' if M.rw(M.text + S['firecur']) else 'F'
bad = 0
for p in range(4):
    base = M.text + S['fire%s%d' % (cur, p)]
    a = np.array([[(M.rw(base + y * FF.BW * 2 + w * 2) >> (15 - i)) & 1 for w in range(FF.BW) for i in range(16)] for y in range(FF.FH)])
    bad += int((a != ref[p]).sum())
print('frames', n, 'fire planes differ', bad)
Image.fromarray(M.screen_rgb()[1]).resize((640, 400)).save('out/fire%d.png' % OBJ + '')
