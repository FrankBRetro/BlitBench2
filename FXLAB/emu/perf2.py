import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
from m68k import Machine
from syms import prg_syms
data=open('../FXLAB.PRG','rb').read(); S=prg_syms(data)
for k in [int(x) for x in sys.argv[1:]]:
    M=Machine(); M.load_prg(data); poked=False; steps=0; st={}
    while True:
        M.step(); steps+=1
        if not poked and M.vbls>=2: M.ww(M.text+S['fxi'],k); M.ww(M.text+S['skip'],1); poked=True
        if poked and M.rw(M.text+S['fxi'])==k:
            ft=M.rw(M.text+S['ft'])
            if ft not in st: st[ft]=steps
            if ft>=30: break
    print(k, 'instr/frame', (st[30]-st[10])//20, flush=True)
