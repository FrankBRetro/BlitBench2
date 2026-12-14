import sys; sys.path.insert(0,'.'); sys.path.insert(0,'..')
import numpy as np, model
from m68k import Machine
from syms import prg_syms
data=open('LINESTE.PRG','rb').read(); S=prg_syms(data)
M=Machine(); M.load_prg(data)
T=model.tables(); T2=model.tables2()
def w(n,i=0): return M.rw(M.text+S[n]+2*i)
seen=0
while True:
    pc=M.pc
    if M.mem[pc]==0x3e and M.mem[pc+1]==0x3c and M.rw(pc+2)==0xa100:
        seen+=1
        if (M.D[6]&0xffff)==6: break
    M.step()
b=w('buf')^1; n=w('hcount',b); head=w('hhead',b)
cands=[]
for age in range(n):
    a=M.text+S['ring']+((head-age)&511)*8
    L=tuple(M.rw(a+k*2) for k in range(4))
    R=model.Screen(); model.blt_line2(R,T,T2,*L,1)
    if R.pix()[30,176]: cands.append((age,L))
print('lines through (176,30):', cands)
print('BLITTER STATE (program run):', M.blt.r, 'buffer %08x' % M.blt.buffer, 'half', ['%04x'%h for h in M.blt.half])
print('vars: fill', w('fill'), 'scene', w('scene'), 'mode', w('mode'))
import pickle; pickle.dump(cands, open('cands.pkl','wb'))

import struct
tl,dl=struct.unpack('>II',data[2:10])
F=Machine(); F.load_prg(data)
lo=M.text; hi=M.text+tl+dl
diff=[a for a in range(lo,hi) if M.mem[a]!=F.mem[a]]
print('changed bytes in text+data:', len(diff))
inv=sorted((v,k) for k,v in S.items())
def sym(a):
    o=a-M.text; best=None
    for v,k in inv:
        if v<=o: best=(k,o-v)
        else: break
    return best
runs=[]
for a in diff:
    if runs and a==runs[-1][1]+1: runs[-1][1]=a
    else: runs.append([a,a])
for r in runs[:20]: print('  $%06x-$%06x'%tuple(r), sym(r[0]), 'was', F.mem[r[0]:r[1]+1].hex(), 'now', M.mem[r[0]:r[1]+1].hex())
