"""CUBEBOB as a module of BlitBench 2: the same code as CUBEBOB.PRG / runami/CUBEBOB, its every label prefixed cb_ (so
nothing clashes), its start a subroutine - cb_start: every screen once, unattended (STE: Space the next, Esc the rest
skipped; A500: the right button the next, the left the rest skipped), the counts in cb_results (10 words a screen: the
cubes at 50 .. 5 Hz - a frame in 1 .. 10 VBLs; 0: not measured), then back. The STE's: called in supervisor mode in low resolution, its
memory Malloc'd (none: nothing measured); the A500's: called with the system running (before BlitBench takes the
machine over), its memory AllocMem'd, its chip tables a hunk of their own.
(C) 2026 Francis C Bullen - MIT licence"""
import re
import cb_st, cb_ami, cb_data as C

def symbols(src):
    s = set()
    for ln in src.split('\n'):
        m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*):', ln) or re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\s+equ\b', ln)
        if m: s.add(m.group(1))
    return s

def prefix(src, pre='cb_'):
    """every symbol the module defines: pre + its name (outside quoted text)"""
    syms = symbols(src)
    rx = re.compile(r'\b(' + '|'.join(sorted(syms, key=len, reverse=True)) + r')\b')
    out = []
    for ln in src.split('\n'):
        m = re.match(r'^([A-Za-z_.][A-Za-z0-9_]*:?)?(\s+[A-Za-z.][A-Za-z0-9.]*)?', ln)   # (the label, the opcode: kept apart -
        lab, op = m.group(1) or '', m.group(2) or ''                                  # a label may share an opcode's name)
        if lab and not lab.endswith(':') and not op: lab, op = '', ''                # (a line with no label: from its start)
        if lab.endswith(':') or (lab and re.match(r'^\S', ln)): head = rx.sub(lambda q: pre + q.group(1), lab) + op
        else: head = lab + op
        rest = ln[len(lab) + len(op):]
        parts = re.split(r'("[^"]*"|\'[^\']*\')', rest)
        out.append(head + ''.join(p if (p[:1] in '"\'' and len(p) > 1) else rx.sub(lambda q: pre + q.group(1), p) for p in parts))
    return '\n'.join(out)

ST_START = r''';;; ---- CUBEBOB in BlitBench 2: every screen once, unattended; the counts in results
start:	movem.l	d0-d7/a0-a6,-(sp)
	clr.w	cbstat				; (0: run; 1: a file missing; 2: no memory)
	lea	results,a0			; (none yet: the counts, the windows' frames and VBLs)
	move.w	#%(NRES)d-1,d0
.xcr:	clr.w	(a0)+
	dbra	d0,.xcr
	move.l	#%(ALLOC)d,-(sp)			; its memory: the screens, the work area, the path table, the file buffer
	move.w	#$48,-(sp)			; Malloc
	trap	#1
	addq.l	#6,sp
	tst.l	d0
	ble	.xnm
	move.l	d0,mblk
	add.l	#255,d0
	clr.b	d0
	move.l	d0,scr0
	move.l	d0,drawscr
	add.l	#32000,d0
	move.l	d0,scr1
	add.l	#32000,d0
	move.l	d0,scr2
	add.l	#32000,d0
	move.l	d0,work
	add.l	#%(WORK)d,d0
	move.l	d0,ptab
	add.l	#%(PTAB)d,d0
	move.l	d0,pkbuf
	lea	$ffff8240.w,a0			; (the palette and the screen, to put back)
	lea	oldpal,a1
	moveq	#15,d0
.xsp:	move.w	(a0)+,(a1)+
	dbra	d0,.xsp
	move.b	$ffff8201.w,oldvb
	move.b	$ffff8203.w,oldvb+1
	clr.l	lname
	clr.w	quit
	clr.w	skip
	clr.w	done
	clr.w	bufi
	clr.w	scr
.xsc:	bsr	scr_init
	tst.w	quit
	bne.s	.xout
.xfr:	bsr	do_frame
	bsr	swap
	bsr	adapt
	bsr	keys
	tst.w	quit
	bne.s	.xout
	tst.w	done
	bne.s	.xnx
	tst.w	skip
	beq.s	.xfr
.xnx:	clr.w	skip
	clr.w	done
	addq.w	#1,scr
	cmp.w	#%(NSCR)d,scr
	blo.s	.xsc
.xout:	move.b	oldvb,$ffff8201.w		; back: BlitBench's screen and palette
	move.b	oldvb+1,$ffff8203.w
	lea	oldpal,a0
	lea	$ffff8240.w,a1
	moveq	#15,d0
.xrp:	move.w	(a0)+,(a1)+
	dbra	d0,.xrp
	move.w	#37,-(sp)			; Vsync
	trap	#14
	addq.l	#2,sp
	move.l	mblk,-(sp)
	move.w	#$49,-(sp)			; Mfree
	trap	#1
	addq.l	#6,sp
.xnm:	move.w	#2,cbstat
	movem.l	(sp)+,d0-d7/a0-a6
	rts

'''

def st_module(bdir):
    s = cb_st.source(bdir)
    a = s.index('start:'); b = s.index(';;; ---- a screen: both screens cleared')
    alloc = 96256 + C.work_size(False) + C.PTAB + max(len(v) for v in C.files().values()) + 16
    import cb_intro
    s = s[:a] + cb_intro.hook(ST_START % dict(NRES=3 * C.NST * len(C.SCREENS), ALLOC=alloc, WORK=C.work_size(False), PTAB=C.PTAB, NSCR=len(C.SCREENS)), '.xout') + s[b:]
    for ln in ('screens:\tds.b\t64256\n', ):
        s = s.replace(ln, '')
    s = re.sub(r'\nworkmem:\tds\.b\t\d+\nptabmem:\tds\.b\t\d+\npkmem:\tds\.b\t\d+\n', '\nmblk:\tds.l\t1\noldvb:\tds.w\t1\n', s)
    assert 'mblk:' in s and 'workmem' not in s
    return prefix(s)

AMI_LOOP_OLD = """	blo.s	.xsc
	bsr	showres				; the counts shown; the right button again, the left quit
	tst.w	quit
	bne.s	.xqt
	clr.w	scr
	bra.s	.xsc
.xqt:	bsr	giveback
	bsr	savetxt				; (the results saved: CUBEBOB.TXT)
"""
AMI_LOOP_NEW = """	blo.s	.xsc
.xqt:	bsr	giveback
"""

def ami_module(bdir, hk_any, hk_chip):
    s = cb_ami.source(bdir, 0)
    s = re.sub(r'^\t\.68000\n\t\.org\t\$0\n', '', s, flags=re.M)
    assert AMI_LOOP_OLD in s
    s = s.replace(AMI_LOOP_OLD, AMI_LOOP_NEW)
    a = s.index('start:\tmovem.l\td1-d7/a0-a6,-(sp)\n')
    s = s[:a] + ''';;; ---- CUBEBOB in BlitBench 2: every screen once, unattended; the counts in results
start:\tmovem.l\td1-d7/a0-a6,-(sp)
\tlea\tresults,a0
\tmove.w\t#%d-1,d0
.xcr:\tclr.w\t(a0)+
\tdbra\td0,.xcr
\tclr.l\tlname
\tclr.w\tquit
\tclr.w\tdone
''' % (3 * C.NST * len(C.SCREENS)) + s[a + len('start:\tmovem.l\td1-d7/a0-a6,-(sp)\n'):]
    s = 'hk_0_any:\n' + s
    s = prefix(s)
    s = s.replace('cb_hk_0_any:', 'hk_%d_any:' % hk_any).replace('cb_hk_1_chip:', 'hk_%d_chip:' % hk_chip)
    return s

if __name__ == '__main__':
    import os, sys
    here = os.path.dirname(os.path.abspath(__file__)); bdir = os.path.join(here, 'build')
    st = st_module(bdir); am = ami_module(bdir, 90, 91)
    open(os.path.join(bdir, 'cbmod_st.s'), 'w').write(st); open(os.path.join(bdir, 'cbmod_ami.s'), 'w').write(am)
    for nm, src in (('st', st), ('ami', am)):
        bad = [x for x in symbols(src) if not x.startswith('cb_') and not x.startswith('hk_')]
        print(nm, len(src.split('\n')), 'lines; unprefixed symbols:', bad[:10])
