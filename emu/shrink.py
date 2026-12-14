import sys, random, pickle; sys.path.insert(0,'.'); sys.path.insert(0,'..')
import numpy as np
exec(open('linetest.py').read().split("fn = sys.argv[1]")[0])
full=pickle.load(open('seq.pkl','rb'))
def bad(lst):
    M.mem[drawscr:drawscr+32000]=bytes(32000); R=model.Screen()
    for L,c in lst: call('blt_line',*L,c); model.blt_line2(R,T,T2,*L,c)
    return (R.p!=screen(drawscr).p).any()
print('whole sequence bad:', bad(full))
# the shortest tail that is still bad
lo=1
while not bad(full[-lo:]): lo*=2
print('tail of', lo, 'is bad')
cur=full[-lo:]
# drop lines one at a time while it stays bad (keep the last)
i=0
while i < len(cur)-1:
    t=cur[:i]+cur[i+1:]
    if bad(t): cur=t
    else: i+=1
print('minimal:', cur)
