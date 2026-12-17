# effect 1 (span fills, five ways a frame each in turn; the torus, then the cube) against fx_spans.model: N rounds of
# the ways for each object (the cube by moving the effect's start back); a screenshot of each way
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
from m68k import Machine
from syms import prg_syms
import fx_spans as FS, fx_list
from PIL import Image
K = [i for i, f in enumerate(fx_list.FX) if f['init'] == 'sps_init'][0]
data = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'FXLAB.PRG'), 'rb').read(); S = prg_syms(data)
FO = [FS.frames(), FS.cframes()]
N = int(sys.argv[1]) if len(sys.argv) > 1 else 2
M = Machine(); M.load_prg(data)
M = Machine(); M.load_prg(data); poked = False; last = -1; bad = 0; checked = 0; obj = 0; start = None
os.makedirs('out', exist_ok=True)
while True:
    M.step()
    if M.icount % 300: continue
    if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], K); M.ww(M.text + S['skip'], 1); poked = True
    ft = M.rw(M.text + S['ft'])
    if poked and M.rw(M.text + S['fxi']) == K and ft != last and ft > 0:
        last = ft
        w = M.rw(M.text + S['spsm'])                      # (the way the frame just shown was drawn)
        if obj == 1 and start is None: start = ft; M.wl(M.text + S['fx0'], (M.rl(0x462) - FS.OBJ_VBL - 5) & 0xffffffff)
        o = M.rw(M.text + S['spsob'])
        if ft > 2 and (start is None or ft > start + 2):
            pix = M.screen_rgb()[0]
            img = FS.model(FO[o][((ft - 1) // FS.NWAYS) % FS.NFS])
            d = int((pix[FS.TEXT_ROWS:] != img[FS.TEXT_ROWS:]).sum())
            bad += d > 0; checked += 1
            print('%s frame %3d way %d (%s): %s' % (FS.OBJS[o], ft - 1, w, FS.LABELS[w], 'diff %d' % d if d else 'OK'), flush=True)
            base = 3 if start is None else start + 3
            if ft - base >= FS.NWAYS * (N - 1):
                Image.fromarray(M.screen_rgb()[1]).resize((640, 400), Image.NEAREST).save('out/spans_%s_%s.png' % (FS.OBJS[o], FS.LABELS[w]))
            if ft - base >= FS.NWAYS * N - 1:
                if obj == 1: break
                obj = 1
print('effect %d: %d frames checked, %d ways x 2 objects, %d differ' % (K + 1, checked, FS.NWAYS, bad))
