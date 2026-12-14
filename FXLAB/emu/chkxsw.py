# the Y distorter's x swing: at fx16_c1 (before plane 1 is cleared) every band row of plane 0 = plane 1 shifted
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
from PIL import Image
from m68k import Machine
from syms import prg_syms
import fx_ydist as Y, fx_more as FMORE, fx_list
k = [f['name'] for f in fx_list.FX].index('Y distorter, 4 pixels a column')
data = open('../FXLAB.PRG', 'rb').read(); S = prg_syms(data)
YC, HC = Y.Y0 - Y.AMP, 2 * Y.AMP + FMORE.TXH
M = Machine(); M.load_prg(data); poked = False; jumped = False; c1 = M.text + S['fx16_c1']; n = bad = 0
def plane(p, y):
    a = M.rl(M.text + S['drawscr']) + y * 160 + 2 * p
    return np.unpackbits(np.array([M.rw(a + 8 * w) for w in range(20)], '>u2').view(np.uint8))
while n < 6:
    M.step()
    if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], k); M.ww(M.text + S['skip'], 1); poked = True
    if poked and not jumped and M.rw(M.text + S['fxi']) == k and M.rw(M.text + S['ft']) == 1:
        M.wl(M.text + S['fx0'], M.rl(0x462) - 400); jumped = True       # (on to the second half)
    if poked and M.pc == c1 and M.rw(M.text + S["ft"]) >= 60:
        ft, A = M.rw(M.text + S['ft']), M.rw(M.text + S['fx16a'])
        for y in range(HC):
            d = Y.xshift(y, ft, A); p1 = plane(1, YC + y); want = np.zeros(320, np.uint8)
            if d >= 0: want[d:] = p1[:320 - d]
            else: want[:320 + d] = p1[-d:]
            if (plane(0, YC + y) != want).any(): bad += 1
        n += 1; print('frame', ft, 'A', A, 'bad rows so far', bad, 'pixels', sum(plane(0, YC + y).sum() for y in range(HC)), flush=True)
        if n == 6:
            for _ in range(3000): M.step()
            Image.fromarray(M.screen_rgb()[1]).resize((640, 400)).save('out/xswing.png')
print('x swing: bad rows', bad)
