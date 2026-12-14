# effect k's frames as the screen would look with its rasters (the model runs no interrupts: applied here)
# preview.py k out frame...
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
import numpy as np
from PIL import Image
from m68k import Machine
from syms import prg_syms
data = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'FXLAB.PRG'), 'rb').read(); S = prg_syms(data)
k, out = int(sys.argv[1]), sys.argv[2]; fr = [int(x) for x in sys.argv[3:]]
os.makedirs(out, exist_ok=True)
def rgb(w):
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
    return (n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15))
M = Machine(); M.load_prg(data); poked = False; done = set()
while True:
    M.step()
    if M.icount % 500: continue
    if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], k); M.ww(M.text + S['skip'], 1); poked = True
    if not (poked and M.rw(M.text + S['fxi']) == k): continue
    ft = M.rw(M.text + S['ft'])
    for f in fr:
        if ft >= f and f not in done:
            done.add(f)
            pix = M.screen_rgb()[0]
            pal = [rgb(w) for w in M.palette]
            img = np.array(pal, np.uint8)[pix]
            if M.rw(M.text + S['rason']):
                tab = M.rl(M.text + S['rasnext']); split = M.rw(M.text + S['rassplit'])
                p1 = M.rl(M.text + S['raspal1']); p2 = M.rl(M.text + S['raspal2'])
                for y in range(200):
                    pw = p2 if split and y >= split else p1
                    P = [rgb(M.rw(tab + 2 * y))] + [rgb(M.rw(pw + 2 * i)) for i in range(1, 16)]
                    img[y] = np.array(P, np.uint8)[pix[y]]
            Image.fromarray(img).resize((640, 400), Image.NEAREST).save('%s/p%02d_%03d.png' % (out, k, f))
    if len(done) == len(fr): break
