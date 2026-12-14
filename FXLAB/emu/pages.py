import sys; import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu')); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from PIL import Image
from m68k import Machine
from syms import prg_syms
data=open('../FXLAB.PRG','rb').read(); S=prg_syms(data)
for k in [int(x) for x in sys.argv[1:]]:
    M=Machine(); M.load_prg(data); poked=False; v0=None
    while True:
        M.step()
        if M.icount%1000: continue
        if not poked and M.vbls>=3:
            M.ww(M.text+S['fxi'],k-1 if k else 0); M.ww(M.text+S['skip'],1 if k else 0); poked=True; v0=M.vbls
        if poked and M.vbls-v0>40 and M.rw(M.text+S['fxi'])==k: Image.fromarray(M.screen_rgb()[1]).resize((640,400),Image.NEAREST).save('out/page%02d.png'%k); break
