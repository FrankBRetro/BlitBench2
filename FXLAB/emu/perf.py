import sys; import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu')); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import m68k
from m68k import Machine
from syms import prg_syms
data=open('../FXLAB.PRG','rb').read(); S=prg_syms(data)
words=[0]
orig=m68k.Blitter.run
def run(b):
    w0=b.words; orig(b); words[0]+=b.words-w0
m68k.Blitter.run=run
for k in range(11):
    M=Machine(); M.load_prg(data); poked=False; steps=0; st={}
    while True:
        M.step(); steps+=1
        if not poked and M.vbls>=2: M.ww(M.text+S['fxi'],k); M.ww(M.text+S['skip'],1); poked=True
        if poked and M.rw(M.text+S['fxi'])==k:
            ft=M.rw(M.text+S['ft'])
            if ft not in st: st[ft]=(steps,words[0])
            if ft>=40: break
    (s0,w0),(s1,w1)=st[20],st[40]
    print(k, 'instr/frame %d  blit words/frame %d' % ((s1-s0)/20, (w1-w0)/20))
