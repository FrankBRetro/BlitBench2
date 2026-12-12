import sys; sys.path.insert(0,'.')
from m68k import Machine
from syms import prg_syms
data=open('LINESTE.PRG','rb').read(); S=prg_syms(data)
M=Machine(); M.load_prg(data)
def v(n, size=2): a=M.text+S[n]; return M.rw(a) if size==2 else M.rl(a)
target = int(sys.argv[1]) if len(sys.argv)>1 else 300000
while M.icount < target: M.step()
head=v('head'); print('tick',v('tick'),'head',head,'nlines',v('nlines'))
for i in range(6):
    a=M.text+S['ring']+((head-i)&511)*8
    print([M.rw(a+k*2) for k in range(4)])
