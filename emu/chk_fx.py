# LINES scene 6 (FXLAB's effects): run effect argv[1] (the fill), compare with FXLAB's models where there is one
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'FXLAB')); sys.path.insert(0, os.path.join(HERE, '..', 'FXLAB'))
import numpy as np
from PIL import Image
from m68k import Machine
from syms import prg_syms
import gen_fx, fx_mirror as MI, fx_wire as Wm
def drawn(M, S):
    a = M.rl(M.text + S['drawscr']); b = bytes(M.mem[a:a + 32000])
    w = np.frombuffer(b, '>u2').reshape(200, 20, 4)
    bits = np.unpackbits(w.astype('>u2').view(np.uint8).reshape(200, 20, 4, 2), axis=3)  # (200,20,4,16)
    out = np.zeros((200, 320), np.uint8)
    for p in range(4): out |= (bits[:, :, p, :].reshape(200, 320) << p).astype(np.uint8)
    return out
k = int(sys.argv[1]); NFR = int(sys.argv[2]) if len(sys.argv) > 2 else 12
data = open(os.path.join(HERE, '..', 'BLTBNCH2.PRG'), 'rb').read(); S = prg_syms(data)
M = Machine(); M.load_prg(data); poked = False; last = -1; n = bad = 0
lab, ini = gen_fx.BFX[k % gen_fx.NBF][:2]
ref = None
if ini.startswith('mir_init'):
    m = int(ini[-1]); ref = MI.model(MI.MODE[m][0], NFR, MI.MODE[m][1])
elif ini == 'wl_init' and gen_fx.BFX[k % gen_fx.NBF][6][1] == 0:
    Fr = Wm.frames(); ref = [Wm.model(Fr[f % Wm.NF]) for f in range(NFR)]
while True:
    M.step()
    if M.icount % 300: continue
    if not poked and M.vbls >= 3:
        M.ww(M.text + S['scene'], 6); M.ww(M.text + S['fill'], k); M.ww(M.text + S['fx_cur'], 0xffff); poked = True
    if not poked: continue
    ft = M.rw(M.text + S['ft'])
    if ft != last and ft > 0 and M.rw(M.text + S['fx_cur']) == k:
        last = ft
        if ref is not None and ft <= NFR:
            d = (drawn(M, S)[24:] != ref[ft - 1][24:]); n += 1
            if d.any(): bad += 1; print('frame', ft - 1, 'diff', d.sum(), flush=True)
        if ft >= NFR:
            Image.fromarray(M.screen_rgb()[1]).resize((640, 400)).save(os.path.join(HERE, 'out', 'fx%02d.png' % k)); break
print('%d %s: frames %d, checked %d, bad %d' % (k, lab, last, n, bad))
