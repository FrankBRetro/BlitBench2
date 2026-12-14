# every effect, both passes: runs a few frames, no faults; the last frame of each saved (with its rasters)
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
import numpy as np
from PIL import Image
from m68k import Machine, BusError, AddrError, CPUException, Exit
from syms import prg_syms
data = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'FXLAB.PRG'), 'rb').read(); S = prg_syms(data)
def rgb(w):
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
    return (n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15))
NF = int(sys.argv[1]) if len(sys.argv) > 1 else 16
for ps in (0, 1):
    for k in range(NF):
        M = Machine(); M.load_prg(data); poked = False
        try:
            while True:
                M.step()
                if M.icount % 1000: continue
                if not poked and M.vbls >= 2:
                    M.ww(M.text + S['fxi'], k); M.ww(M.text + S['pass'], ps); M.ww(M.text + S['skip'], 1); poked = True
                if poked and M.rw(M.text + S['fxi']) == k and M.rw(M.text + S['ft']) >= 12:
                    pix = M.screen_rgb()[0]; img = np.array([rgb(w) for w in M.palette], np.uint8)[pix]
                    if M.rw(M.text + S['rason']):
                        tab = M.rl(M.text + S['rasnext']); split = M.rw(M.text + S['rassplit'])
                        p1 = M.rl(M.text + S['raspal1']); p2 = M.rl(M.text + S['raspal2'])
                        for y in range(200):
                            pw = p2 if split and y >= split else p1
                            P = [rgb(M.rw(tab + 2 * y))] + [rgb(M.rw(pw + 2 * i)) for i in range(1, 16)]
                            img[y] = np.array(P, np.uint8)[pix[y]]
                    Image.fromarray(img).save('out/s%d_%02d.png' % (ps, k)); break
                if M.vbls > 3000: print('timeout', ps, k); break
        except (BusError, AddrError, CPUException, Exit) as e:
            print('FAULT pass', ps, 'effect', k + 1, e, hex(M.pc - M.text))
    print('pass', ps, 'done', flush=True)
