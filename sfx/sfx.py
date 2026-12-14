"""Self-extracting TOS programs for BlitBench 2: each one small enough for a 720K floppy, holding some of the files
LZ4-compressed; run it (from the folder where they should go) and it writes them there. sfx.py [OUTDIR]
  BB2PROG.TOS: BLTBNCH2.PRG          BB2DATA.TOS: CUBEBOB's .PK files
(C) 2026 Francis C Bullen - MIT licence"""
import os, sys, subprocess
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here); sys.path.insert(0, os.path.dirname(here))
import lz4c
from version import VERSION
LINES = os.path.dirname(here)
RMAC = os.environ.get('RMAC') or __import__('shutil').which('rmac') or '/tmp/rmacb/rmac/rmac'
FLOPPY = 700 * 1024                                         # (a 720K disk's free space, less a margin)
PARTS = [('BB2PROG.TOS', ['BLTBNCH2.PRG']),
         ('BB2DATA.TOS', ['CB25.PK', 'CB27.PK', 'CB28.PK', 'CB29.PK', 'CUBE.PK', 'FRUSTUM.PK', 'TORUS.PK'])]

ASM = r''';;; %(NAME)s - BlitBench 2 v%(V)s, self-extracting: writes its files into the current folder. (C) 2026 Francis C Bullen - MIT
	.text
start:	move.l	4(sp),a5			; the basepage: keep the program (and a 4K stack), give the rest back
	move.l	12(a5),d0
	add.l	20(a5),d0
	add.l	28(a5),d0
	add.l	#$1100,d0
	move.l	a5,d1
	add.l	d0,d1
	and.l	#-2,d1
	move.l	d1,sp
	move.l	d0,-(sp)
	move.l	a5,-(sp)
	clr.w	-(sp)
	move.w	#$4a,-(sp)			; Mshrink
	trap	#1
	lea	12(sp),sp
	lea	t_hello,a0
	bsr	say
	move.l	#%(MAXOUT)d,-(sp)		; the largest file's room
	move.w	#$48,-(sp)			; Malloc
	trap	#1
	addq.l	#6,sp
	tst.l	d0
	ble	nomem
	move.l	d0,buf
	lea	ftab,a4
next:	move.l	(a4)+,d0			; a file: its name, its packed data and length, its length
	beq	done
	move.l	d0,a0
	move.l	a0,a6
	bsr	say
	move.l	(a4)+,a0
	move.l	(a4)+,d7
	move.l	(a4)+,d6
	lea	0(a0,d7.l),a2
	move.l	buf,a1
	bsr	unlz4
	sub.l	buf,a1
	cmp.l	d6,a1
	bne	bad
	clr.w	-(sp)				; Fcreate
	move.l	a6,-(sp)
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bmi	wrerr
	move.w	d0,d5
	move.l	buf,-(sp)			; Fwrite
	move.l	d6,-(sp)
	move.w	d5,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	move.l	d0,d4
	move.w	d5,-(sp)			; Fclose
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	cmp.l	d6,d4
	bne	wrerr
	lea	t_ok,a0
	bsr	say
	bra	next
done:	lea	t_done,a0
	bra.s	fin
nomem:	lea	t_nomem,a0
	bra.s	fin
bad:	lea	t_bad,a0
	bra.s	fin
wrerr:	lea	t_wrerr,a0
fin:	bsr	say
	lea	t_key,a0
	bsr	say
	move.w	#2,-(sp)			; Bconin: a key
	move.w	#2,-(sp)
	trap	#13
	addq.l	#4,sp
	clr.w	-(sp)				; Pterm0
	trap	#1

;;; a0: a 0-ended string to the screen
say:	move.l	a0,-(sp)
	move.w	#9,-(sp)			; Cconws
	trap	#1
	addq.l	#6,sp
	rts

;;; LZ4 block: a0 the packed data, a2 its end, a1 where to (a1: past the last byte written)
unlz4:	cmp.l	a2,a0
	bhs.s	.xr
	moveq	#0,d0
	move.b	(a0)+,d0			; the token: literals (high nibble), match (low nibble)
	moveq	#0,d1
	move.b	d0,d1
	lsr.b	#4,d1
	cmp.b	#15,d1
	bne.s	.xlt
.xle:	moveq	#0,d2
	move.b	(a0)+,d2
	add.l	d2,d1
	cmp.b	#255,d2
	beq.s	.xle
	bra.s	.xlt
.xlc:	move.b	(a0)+,(a1)+
.xlt:	subq.l	#1,d1
	bcc.s	.xlc
	cmp.l	a2,a0
	bhs.s	.xr
	moveq	#0,d2				; the offset: 16 bits, low byte first
	move.b	(a0)+,d2
	moveq	#0,d3
	move.b	(a0)+,d3
	lsl.w	#8,d3
	or.w	d3,d2
	move.l	a1,a3
	sub.l	d2,a3
	moveq	#0,d1
	move.b	d0,d1
	and.b	#15,d1
	cmp.b	#15,d1
	bne.s	.xm
.xme:	moveq	#0,d2
	move.b	(a0)+,d2
	add.l	d2,d1
	cmp.b	#255,d2
	beq.s	.xme
.xm:	addq.l	#3,d1				; (4 at least: 3, then the loop's one more)
.xmc:	move.b	(a3)+,(a1)+
	subq.l	#1,d1
	bcc.s	.xmc
	bra.s	unlz4
.xr:	rts

	.data
t_hello:	dc.b	13,10,'BlitBench 2 v%(V)s - %(NAME)s: unpacking into this folder',13,10,0
t_ok:		dc.b	' ok',13,10,0
t_done:		dc.b	'Done.',13,10,0
t_nomem:	dc.b	'Not enough memory (%(MAXK)dK free needed).',13,10,0
t_bad:		dc.b	13,10,'The packed data is damaged: copy %(NAME)s again.',13,10,0
t_wrerr:	dc.b	13,10,'Could not write the file (disk full or write-protected?).',13,10,0
t_key:		dc.b	'Press a key.',13,10,0
%(NAMES)s
	.even
ftab:
%(FTAB)s
	dc.l	0
%(BLOBS)s
	.bss
buf:	ds.l	1
'''

def build(outdir):
    os.makedirs(outdir, exist_ok=True); bdir = os.path.join(here, 'build'); os.makedirs(bdir, exist_ok=True)
    made = []
    for name, files in PARTS:
        names = []; ftab = []; blobs = []; maxout = 0
        for k, f in enumerate(files):
            d = open(os.path.join(LINES, f), 'rb').read(); c = lz4c.compress(d)
            assert lz4c.decompress(c, len(d)) == d
            p = os.path.join(bdir, f + '.lz4'); open(p, 'wb').write(c)
            names.append("n%d:\tdc.b\t'%s',0" % (k, f)); ftab.append('\tdc.l\tn%d,z%d,%d,%d' % (k, k, len(c), len(d)))
            blobs.append('\t.even\nz%d:\t.incbin\t"%s"' % (k, p)); maxout = max(maxout, len(d))
        src = os.path.join(bdir, name + '.s')
        open(src, 'w').write(ASM % dict(NAME=name, V=VERSION, MAXOUT=maxout + 16, MAXK=maxout // 1024 + 1, NAMES='\n'.join(names),
                                        FTAB='\n'.join(ftab), BLOBS='\n'.join(blobs)))
        out = os.path.join(outdir, name)
        r = subprocess.run([RMAC, '-p', '-o', out, src], capture_output=True, text=True)
        if r.returncode or 'rror' in r.stdout + r.stderr: print(r.stdout, r.stderr); sys.exit(1)
        sz = os.path.getsize(out); assert sz < FLOPPY, '%s: %d bytes - too big for a floppy' % (name, sz)
        print('%s: %d bytes (%s)' % (name, sz, ', '.join(files))); made.append(out)
    return made

if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(LINES, 'dist'))
