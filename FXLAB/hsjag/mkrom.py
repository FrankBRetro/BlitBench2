"""wrap the raw image (org $4000) in a 1 MB cartridge (.j64): the header at $800400 (run address $802000), a loader
at $802000 that copies the image to $4000 and jumps there; the image at $802100"""
import sys, subprocess, os
raw = open(sys.argv[1], 'rb').read()
if len(raw) & 3: raw += bytes(4 - (len(raw) & 3))
loader = '''	.68000
	.org	$802000
	move.w	#$2700,sr
	lea	$3ff0,sp
	lea	$802100,a0
	lea	$4000,a1
	move.l	#%d,d0
.c:	move.l	(a0)+,(a1)+
	subq.l	#1,d0
	bne.s	.c
	jmp	$4000
''' % (len(raw) // 4)
open('/tmp/hsjag_ldr.s', 'w').write(loader)
subprocess.check_call([os.environ.get('RMAC', 'rmac'), '-fr', '-o', '/tmp/hsjag_ldr.bin', '/tmp/hsjag_ldr.s'])
ldr = open('/tmp/hsjag_ldr.bin', 'rb').read()
size = 1 << 20
while 0x2100 + len(raw) > size: size *= 2
rom = bytearray(b'\xff' * size)
rom[0x400:0x40c] = bytes.fromhex('04040404') + (0x802000).to_bytes(4, 'big') + bytes(4)
rom[0x2000:0x2000 + len(ldr)] = ldr
rom[0x2100:0x2100 + len(raw)] = raw
open(sys.argv[2], 'wb').write(rom)
print(sys.argv[2], len(rom))
