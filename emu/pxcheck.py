# run LINESTE.PRG to each test step's screenshot hook; compare its pixel count with one from the ring
import sys; sys.path.insert(0,'.')
from m68k import Machine
from syms import prg_syms
data=open('LINESTE.PRG','rb').read(); S=prg_syms(data)
M=Machine(); M.load_prg(data)
def w(n,i=0): return M.rw(M.text+S[n]+2*i)
def l(n): return M.rl(M.text+S[n])
upto = int(sys.argv[1]) if len(sys.argv)>1 else 3
seen=0; pxn_prev=None
while True:
    pc=M.pc
    if M.mem[pc]==0x3e and M.mem[pc+1]==0x3c and M.rw(pc+2)==0xa100:
        b=w('buf')^1; n=w('hcount',b); head=w('hhead',b)
        tot=0
        for age in range(n):
            a=M.text+S['ring']+((head-age)&511)*8
            x0,y0,x1,y1=(M.rw(a+k*2) for k in range(4)); tot+=max(abs(x1-x0),abs(y1-y0))+1
        print('step %d mode %d lines %d: pixels a frame (draw + erase) ~%d; program shows PIX/S %d, FPS %d (x FPS = %d)'%(
            M.D[6]&0xffff, w('mode'), n, 2*tot, l('pxs'), w('fps'), 2*tot*w('fps')))
        seen+=1
        if seen>upto: break
    M.step()
from PIL import Image
pix,rgb=M.screen_rgb(); Image.fromarray(rgb[:22]).resize((960,66),Image.NEAREST).save('status.png')
