# the meshes (effects 11-13) against fx_mesh.model, every 9th frame
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
from m68k import Machine
from syms import prg_syms
import fx_mesh as FM
from PIL import Image
data = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'FXLAB.PRG'), 'rb').read(); S = prg_syms(data)
for k, fr, nf in ((10, FM.frames11(), FM.NF11), (11, FM.frames12(), FM.NF12), (12, FM.frames13(), FM.NF13)):
    M = Machine(); M.load_prg(data); poked = False; last = -1; bad = 0
    while True:
        M.step()
        if M.icount % 300: continue
        if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], k); M.ww(M.text + S['skip'], 1); poked = True
        ft = M.rw(M.text + S['ft'])
        if poked and M.rw(M.text + S['fxi']) == k and ft != last and ft > 0:
            last = ft
            if (ft - 1) % 9 == 0:
                pix = M.screen_rgb()[0]
                img = FM.model(fr[(ft - 1) % nf])
                if k == 11: pix = pix[:FM.HZ]; img = img[:FM.HZ]
                if k == 12: pix = pix & 7; img = img & 7
                d = (pix != img).sum()
                if d: bad += 1; print(k, 'frame', ft - 1, 'diff', d)
            if ft == 40: Image.fromarray(M.screen_rgb()[1]).resize((640, 400), Image.NEAREST).save('out/m%02d.png' % k)
            if ft > 60: break
    print('effect', k + 1, 'bad', bad, flush=True)
