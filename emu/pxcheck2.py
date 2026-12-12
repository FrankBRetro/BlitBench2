import sys; sys.path.insert(0,'.')
from m68k import Machine
from syms import prg_syms
data=open('LINESTE.PRG','rb').read(); S=prg_syms(data)
M=Machine(); M.load_prg(data)
def w(n,i=0): return M.rw(M.text+S[n]+2*i)
def l(n): return M.rl(M.text+S[n])
def lines_px(head,n):
    t=0
    for age in range(n):
        a=M.text+S['ring']+((head-age)&511)*8
        x0,y0,x1,y1=(M.rw(a+k*2) for k in range(4)); t+=max(abs(x1-x0),abs(y1-y0))+1
    return t
E=M.text+S['erase_old']; D=M.text+S['draw_status']; ok=bad=0; start=None
while ok+bad < 60:
    if M.pc==E:
        b=w('buf'); exp=lines_px(w('hhead',b), w('hcount',b)); p0=l('pxn')
    elif M.pc==D and start is not None or (M.pc==D and 'p0' in dir()):
        b=w('buf'); exp2=exp+lines_px(w('hhead',b), w('hcount',b)); got=l('pxn')-p0
        if got>=0:
            if got==exp2: ok+=1
            else: bad+=1; print('frame mismatch: counted', got, 'expected', exp2)
        start=1
    M.step()
print('frames with the right count:', ok, 'wrong:', bad, '(mode %d, %d lines, PIX/S %d, FPS %d)'%(w('mode'), w('nlines'), l('pxs'), w('fps')))
