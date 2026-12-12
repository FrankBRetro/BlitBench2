;;; FASTFIRST: true fast RAM (not chip, not the A500's $C00000 slow RAM) to the front of exec's memory list, so
;;; LoadSeg puts the next program there. Kickstart 1.3 lists the slow RAM first (as Workbench 1.3's FastMemFirst
;;; fixes). (C) 2026 The Blitter Syndicate
	.68000
fastfirst:
	move.l	4.w,a6
	jsr	-132(a6)			; Forbid
	lea	322(a6),a2			; MemList
	move.l	(a2),a3
ffnext:	move.l	(a3),d0				; the next node (0: the list's end)
	beq.s	ffdone
	move.l	a3,a4
	move.l	d0,a3
	move.l	20(a4),d1			; mh_Lower
	cmp.l	#$200000,d1			; below: chip
	blo.s	ffnext
	cmp.l	#$c00000,d1
	blo.s	ffmove				; $200000-$9fffff: Zorro II fast RAM
	cmp.l	#$e00000,d1
	blo.s	ffnext				; $c00000-$dfffff: slow RAM (on the chip bus)
ffmove:	move.b	#10,9(a4)			; ln_Pri: ahead of the rest
	move.l	a4,a1
	jsr	-252(a6)			; Remove
	move.l	a2,a0
	move.l	a4,a1
	jsr	-270(a6)			; Enqueue
	bra.s	ffnext
ffdone:	jsr	-138(a6)			; Permit
	moveq	#0,d0
	rts
