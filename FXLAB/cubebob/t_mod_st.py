"""CUBEBOB's STE module (cb_module.st_module) in a small wrapper program, in the 68000 + blitter model: every screen's
frames checked against the reference, as t_st.py does for CUBEBOB.PRG.  t_mod_st.py [frames a screen]"""
import os, sys, subprocess
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import cb_module, build_st
bdir = os.path.join(here, 'build')
w = r'''	.text
w_start:	move.l	4(sp),a5
	move.l	12(a5),d0
	add.l	20(a5),d0
	add.l	28(a5),d0
	add.l	#$1100,d0
	move.l	d0,-(sp)
	move.l	a5,-(sp)
	clr.w	-(sp)
	move.w	#$4a,-(sp)
	trap	#1
	lea	12(sp),sp
	clr.l	-(sp)
	move.w	#$20,-(sp)
	trap	#1
	addq.l	#6,sp
	bsr	cb_start
	clr.w	-(sp)
	trap	#1
'''
open(os.path.join(bdir, 'twrap.s'), 'w').write(w + cb_module.st_module(bdir))
r = subprocess.run([build_st.RMAC, '-px', '-o', os.path.join(bdir, 'TWRAP.PRG'), os.path.join(bdir, 'twrap.s')], capture_output=True, text=True)
if r.returncode or 'rror' in r.stdout + r.stderr: print(r.stdout[-2000:], r.stderr[-2000:]); sys.exit(1)
os.environ['PRG'] = os.path.join(bdir, 'TWRAP.PRG'); os.environ['PRE'] = 'cb_'
sys.argv = ['t_st.py'] + sys.argv[1:]
exec(compile(open(os.path.join(here, 't_st.py')).read(), 't_st.py', 'exec'))
