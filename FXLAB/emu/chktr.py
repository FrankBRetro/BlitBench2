# the transition: after 5 steps every 32 x 32 tile (rows 0-191) is a quarter turn clockwise; after 10, a half
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
import numpy as np
from PIL import Image
from m68k import Machine
from syms import prg_syms
data = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'FXLAB.PRG'), 'rb').read(); S = prg_syms(data)
k = int(sys.argv[1]) if len(sys.argv) > 1 else 1
M = Machine(); M.load_prg(data); poked = 0; start = None; last = -1; shots = []
def tiles(img, q):
    o = img.copy()
    for ty in range(0, 192, 32):
        for tx in range(0, 320, 32): o[ty:ty + 32, tx:tx + 32] = np.rot90(img[ty:ty + 32, tx:tx + 32], -q)
    return o
while True:
    M.step()
    if poked == 0 and M.vbls >= 2: M.ww(M.text + S['fxi'], k); M.ww(M.text + S['skip'], 1); poked = 1
    if poked == 1 and M.rw(M.text + S['fxi']) == k and M.rw(M.text + S['ft']) >= 30: M.ww(M.text + S['skip'], 1); poked = 2
    if poked == 2 and M.pc == M.text + S['transit']: start = M.screen_rgb()[0].copy(); poked = 3
    if poked == 3:
        n = M.rw(M.text + S['trn'])
        if n != last:
            last = n; pix = M.screen_rgb()[0]
            shots.append(Image.fromarray(M.screen_rgb()[1]).resize((640, 400), Image.NEAREST))
            if n in (5, 10):
                ref = tiles(start, n // 5)
                print('after', n, 'steps: rows 0-191 differ', int((pix[:192] != ref[:192]).sum()))
            if n == 10 or M.rw(M.text + S['fxi']) != k: break
c = Image.new('RGB', (640 * 4, 400))
for i, s in enumerate(shots[1:9:2]): c.paste(s, (i * 640, 0))
c.resize((1280, 200)).save('out/transit.png')
