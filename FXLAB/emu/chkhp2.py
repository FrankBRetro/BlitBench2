# the halftone parallax (fx_hpara) against its model, frame by frame; a screenshot at the end
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
from m68k import Machine
from syms import prg_syms
import fx_hpara2 as H, fx_list
from PIL import Image
K = [i for i, f in enumerate(fx_list.FX) if f['init'] == 'fxp2_init'][0]
data = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'FXLAB.PRG'), 'rb').read(); S = prg_syms(data)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 12
M = Machine(); M.load_prg(data); poked = False; last = -1; bad = checked = 0; ft0 = None
os.makedirs('out', exist_ok=True)
while True:
    M.step()
    if M.icount % 300: continue
    if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], K); M.ww(M.text + S['skip'], 1); poked = True
    if poked and ft0 is None and M.rw(M.text + S['fxi']) == K and M.rw(M.text + S['ft']) >= 1: ft0 = 1; M.wl(M.text + S['fx0'], (M.rl(0x462) - int(os.environ.get('T0', '0'))) & 0xffffffff)
    ft = M.rw(M.text + S['ft'])
    if poked and M.rw(M.text + S['fxi']) == K and ft != last and ft > 0:
        last = ft
        pix = M.screen_rgb()[0]
        tm = M.rw(M.text + S['fxp2tm']); ds = [int((pix != H.model(ft - 1, (tm - j) % H.CYCLE)).sum()) for j in (0, 1)]; d = min(ds); bad += d > 0; checked += 1   # (the clock: this frame's, or already the next one's)
        print('frame %3d t %3d: %s' % (ft - 1, M.rw(M.text + S['fxp2tm']), 'diff %d' % d if d else 'OK'), flush=True)
        if ft >= N or (ft % 25 == 0 and Image.fromarray(M.screen_rgb()[1]).resize((640, 400), Image.NEAREST).save('out/hp2_%03d.png' % ft)):
            Image.fromarray(M.screen_rgb()[1]).resize((640, 400), Image.NEAREST).save('out/hp2.png'); break
print('effect %d: %d frames checked, %d differ' % (K + 1, checked, bad))
