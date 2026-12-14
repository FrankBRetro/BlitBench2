import sys, random; sys.path.insert(0,'.'); sys.path.insert(0,'..')
import numpy as np
exec(open('linetest.py').read().split("fn = sys.argv[1]")[0])
fn=sys.argv[1]; A=[int(v) for v in sys.argv[2:7]]; B=[int(v) for v in sys.argv[7:12]]
M.mem[drawscr:drawscr+32000]=bytes(32000)
call(fn,*A); call(fn,*B)
R=model.Screen(); model.blt_line2(R,T,T2,*A); model.blt_line2(R,T,T2,*B)
E=screen(drawscr); d=(R.pix()!=E.pix())
print('differ', d.sum())
for y in sorted(set(np.nonzero(d)[0]))[:5]: print(y, 'ref', np.nonzero(R.pix()[y])[0], 'emu', np.nonzero(E.pix()[y])[0])
