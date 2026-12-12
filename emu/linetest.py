# call cpu_line / blt_line / sm_line in the emulator for random lines; compare with model.py
import sys, random; sys.path.insert(0,'.'); sys.path.insert(0,'..')
import numpy as np
from m68k import Machine
from syms import prg_syms
import model
data=open('LINESTE.PRG','rb').read(); S=prg_syms(data)
M=Machine(); M.load_prg(data)
# run the start-up until main (tables, blt_init, screens)
while M.pc != M.text+S['main']: M.step()
T = model.tables(); ST = model.smudge_tables(); T2 = model.tables2()
HALT = 0x1e00
def call(fn, x0,y0,x1,y1,c):
    M.D[0],M.D[1],M.D[2],M.D[3],M.D[4] = x0,y0,x1,y1,c
    M.A[7]=0x1f000; M.push(HALT); M.pc = M.text+S[fn]
    n=0
    while M.pc != HALT:
        M.step(); n+=1
        if n > 2_000_000: raise Exception('runaway')
    return n
def screen(base):
    raw = np.frombuffer(bytes(M.mem[base:base+32000]), dtype='>u2').reshape(200,20,4)
    sc = model.Screen()
    for p in range(4): sc.p[p] = raw[:,:,p]
    return sc
drawscr = M.rl(M.text+S['drawscr']) or M.rl(M.text+S['scr0'])
M.wl(M.text+S['drawscr'], drawscr)
scr0=M.rl(M.text+S['scr0']); M.blt.guard=((scr0, scr0+64000),)
fn = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv)>2 else 200
ref = {'cpu_line': lambda s,*a: model.cpu_line(s,*a), 'blt_line': lambda s,*a: model.blt_line2(s,T,T2,*a),
       'sm_line': lambda s,*a: model.blt_line2(s,T,T2,*a)}[fn]
random.seed(5); bad=0
for k in range(N):
    M.mem[drawscr:drawscr+32000] = bytes(32000)
    x0,x1=random.randint(0,319),random.randint(0,319); y0,y1=random.randint(22,199),random.randint(22,199)
    c=random.randint(1,15)
    ex=(random.randint(0,319),random.randint(22,199),random.randint(0,319),random.randint(22,199))
    try: call(fn,x0,y0,x1,y1,c); call(fn,*ex,0)
    except Exception as e:
        print('line',(x0,y0,x1,y1,c),'->',type(e).__name__,e); bad+=1
        if bad>5: break
        continue
    R=model.Screen(); ref(R,x0,y0,x1,y1,c); ref(R,*ex,0)
    E=screen(drawscr)
    if (R.p!=E.p).any():
        bad+=1
        if bad<=5:
            d=(R.pix()!=E.pix()); ys,xs=np.nonzero(d)
            print('line',(x0,y0,x1,y1,c),'differs:',d.sum(),'px; ref',(R.pix()>0).sum(),'emu',(E.pix()>0).sum(), 'first diff at',list(zip(xs[:4],ys[:4])))
print(fn, 'bad', bad, 'of', N)
