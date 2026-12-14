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

# replay: this buffer's whole frame, line by line, against the reference
HALT=0x1e00
def call(fn,x0,y0,x1,y1,c):
    M.D[0],M.D[1],M.D[2],M.D[3],M.D[4]=x0,y0,x1,y1,c
    M.A[7]=0x1f000; M.push(HALT); M.pc=M.text+S[fn]
    while M.pc!=HALT: M.step()
drawscr=M.vbase; M.wl(M.text+S['drawscr'],drawscr)
def scr():
    raw=np.frombuffer(bytes(M.mem[drawscr:drawscr+32000]),dtype='>u2').reshape(200,20,4); E=model.Screen()
    for p in range(4): E.p[p]=raw[:,:,p]
    return E
M.mem[drawscr:drawscr+32000]=bytes(32000)
R=model.Screen()
seq=[]
for age in range(n-1,-1,-1):
    a=M.text+S['ring']+((head-age)&511)*8
    L=tuple(M.rw(a+k*2) for k in range(4)); c=1+age*14//n; seq.append((L,c))
# first: the erase of an older set (as the program: the previous frame's lines of this buffer), then the draw
prev=[]
for age in range(n-1,-1,-1):
    a=M.text+S['ring']+((head-2-age)&511)*8
    prev.append(tuple(M.rw(a+k*2) for k in range(4)))
prevL=None
for L,c in [(p,0) for p in prev]+seq:
    call('blt_line',*L,c); model.blt_line2(R,T,T2,*L,c)
    if (R.p!=scr().p).any():
        print('first divergence at line',L,'colour',c, 'pixels', (R.pix()!=scr().pix()).sum(), 'previous', prevL); break
    prevL=(L,c)
else: print('replay matches')

full=[(p,0) for p in prev]+seq
k=full.index(((236,52,174,29),1))+1
import pickle; pickle.dump(full[:k], open('seq.pkl','wb')); print('sequence of', k, 'lines saved')
