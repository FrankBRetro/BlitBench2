import sys, random; sys.path.insert(0,'.'); sys.path.insert(0,'..')
import numpy as np
exec(open('linetest.py').read().split("fn = sys.argv[1]")[0])
fn=sys.argv[1]; args=[int(v) for v in sys.argv[2:7]]
M.mem[drawscr:drawscr+32000]=bytes(32000)
call(fn,*args)
R=model.Screen(); model.blt_line2(R,T,T2,*args)
E=screen(drawscr); d=(R.pix()!=E.pix())
ys,xs=np.nonzero(E.pix()); print('emu rows', sorted(set(ys))[:3], '..', 'pixels', len(xs)); 
for y in sorted(set(np.nonzero(d)[0]))[:6]: print(y, 'ref', np.nonzero(R.pix()[y])[0], 'emu', np.nonzero(E.pix()[y])[0])
print('differ', d.sum())
