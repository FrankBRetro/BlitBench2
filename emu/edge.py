import sys, random; sys.path.insert(0,'.'); sys.path.insert(0,'..')
import numpy as np
exec(open('linetest.py').read().split("fn = sys.argv[1]")[0])
cases=[]
for (x0,y0) in [(0,22),(319,199),(15,100),(16,100),(160,22),(303,60)]:
    for d in range(-60,61,12):
        cases += [(x0,y0,min(319,max(0,x0+d)),min(199,max(22,y0+d))), (x0,y0,min(319,max(0,x0+d)),min(199,max(22,y0-d))),
                  (x0,y0,x0,min(199,max(22,y0+d))), (x0,y0,min(319,max(0,x0+d)),y0)]
cases += [(5,30,5,30),(319,199,319,199),(0,22,319,199),(0,199,319,22),(0,22,0,199),(0,22,319,22),(13,40,14,200-1),(29,50,45,66)]
bad=0
for fn in ('blt_line','sm_line','cpu_line'):
    ref = model.cpu_line if fn=='cpu_line' else (lambda s,*a: model.blt_line2(s,T,T2,*a))
    for i,cs in enumerate(cases):
        c=i%15+1
        M.mem[drawscr:drawscr+32000]=bytes(32000)
        call(fn,*cs,c); call(fn,*cs[2:],*cs[:2],0) if False else None
        R=model.Screen(); ref(R,*cs,c)
        E=screen(drawscr)
        if (R.p!=E.p).any(): bad+=1; print(fn,cs,'differs',(R.pix()!=E.pix()).sum())
        call(fn,*cs,0)                      # erase it again: nothing left
        if screen(drawscr).pix().any(): bad+=1; print(fn,cs,'erase leaves',screen(drawscr).pix().astype(bool).sum())
print(len(cases),'cases x 3 routines, problems:',bad)
