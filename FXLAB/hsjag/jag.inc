; HSJAG: the Jaguar registers and values it uses (from the Jaguar Technical Reference). (C) 2026 Francis C Bullen - MIT licence
LEVEL0		equ	$100		; 68000 level 0 autovector
VMODE		equ	$f00028
BORD1		equ	$f0002a
HDB1		equ	$f00038
HDB2		equ	$f0003a
HDE		equ	$f0003c
VDB		equ	$f00046
VDE		equ	$f00048
VI		equ	$f0004e
BG		equ	$f00058
OLP		equ	$f00020
INT1		equ	$f000e0
INT2		equ	$f000e2
CLUT		equ	$f00400
C_VIDENA	equ	$0001
G_END		equ	$f0210c
G_PC		equ	$f02110
G_CTRL		equ	$f02114
D_END		equ	$f1a10c
A1_PIXEL	equ	$f0220c
A1_STEP		equ	$f02210
A2_BASE		equ	$f02224
A2_PIXEL	equ	$f02230
A2_STEP		equ	$f02234
B_CMD		equ	$f02238
B_COUNT		equ	$f0223c
CONFIG		equ	$f14002
VIDTYPE		equ	$10		; CONFIG: 0 PAL, 1 NTSC
NTSC_WIDTH	equ	1409		; the display window (pixel clocks, half-lines)
NTSC_HMID	equ	823
NTSC_HEIGHT	equ	241
NTSC_VMID	equ	266
PAL_WIDTH	equ	1381
PAL_HMID	equ	843
PAL_HEIGHT	equ	287
PAL_VMID	equ	322
BRANCHOBJ	equ	3
STOPOBJ		equ	4
O_DEPTH8	equ	(3<<12)
O_NOGAP		equ	(1<<15)
