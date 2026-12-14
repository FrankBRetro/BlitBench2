# BlitBench 2 end to end in the Amiga model: exec / dos / graphics stubbed (their jump tables: a trap each), the VBL
# from the model, MEASV and WARM cut down: the take-over, every configuration, the give-back, BLTBNCH2.TXT
import sys, os, re, subprocess, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_ami
from amodel import AMachine
from m68k import Exit
ORG = 0xc00000                                     # (slow RAM, as AmigaDOS would load it)
src = gen_ami.source(ORG).replace('MEASV\t\tequ\t250', 'MEASV\t\tequ\t3').replace('WARM\t\tequ\t4', 'WARM\t\tequ\t1').replace('add.l\t#125,d0', 'add.l\t#2,d0')
open('/tmp/ami_f.s', 'w').write(src)
r = subprocess.run(['/tmp/rmacb/rmac/rmac', '-fr', '-o', '/tmp/ami_f.bin', '-l*/tmp/ami_f.lst', '/tmp/ami_f.s'], capture_output=True, text=True)
assert not r.returncode, r.stdout
S = {}
for ln in open('/tmp/ami_f.lst'):
    for nm, v, t in re.findall(r'(\S+) ([0-9A-F]{16})  ([tadb])', ln): S[nm] = int(v, 16) + (ORG if t == 't' else 0)
M = AMachine(); b = open('/tmp/ami_f.bin', 'rb').read(); M.mem[0x80000:0x80000 + len(b)] = b
EXEC, DOS, GFX = 0x8000, 0x9000, 0xa000
for base in (EXEC, DOS, GFX):
    for off in range(6, 600, 6): M.ww(base - off, 0x4e4d); M.ww(base - off + 2, 0x4e75)
M.wl(4, EXEC); M.wl(GFX + 34, 0x1234); M.wl(GFX + 38, 0x5678)
files = {}; out = []; heap = [0x50000]
def trap(n):

    if n != 13: raise Exit('trap %d' % n)
    pc = M.pc - 2; lib = min((b for b in (EXEC, DOS, GFX) if b > pc), key=lambda b: b - pc); lvo = pc - lib
    if lib == EXEC:
        if lvo == -552: M.D[0] = {'dos.library': DOS, 'graphics.library': GFX}[cstr(M.A[1])]
        elif lvo == -198: M.D[0] = 0x30000 if M.D[0] <= 0x50000 else 0   # (chip: not more than is free)
        elif lvo == -276: M.D[0] = 0
        elif lvo in (-414, -210, -132, -138): pass
        else: raise Exit('exec LVO %d' % lvo)
    elif lib == DOS:
        if lvo == -30: name = cstr(M.D[1]); M.D[0] = 0 if name == 'EMULATOR.TXT' else 0x777; files[0x777] = name
        elif lvo == -48: out.append(bytes(M.rb(M.D[2] + i) for i in range(M.D[3])).decode()); M.D[0] = M.D[3]
        elif lvo == -36: M.D[0] = 1
        elif lvo == -60: M.D[0] = 0x888
        else: raise Exit('dos LVO %d' % lvo)
    else:
        if lvo in (-222, -270): pass
        else: raise Exit('gfx LVO %d' % lvo)
def cstr(a):
    s = ''
    while M.rb(a): s += chr(M.rb(a)); a += 1
    return s
M.trap = trap
# the stencils' images: their own chip hunk on the Amiga - here put into chip RAM by hand (the blitter's DMA reaches
# chip only), stenchip pointed at them once the program has set it
IMGCHIP = 0x10000
M.mem[IMGCHIP:IMGCHIP + 96768] = bytes(M.rb(S['stenimg'] + i) for i in range(96768))
M.A[7] = 0xf000; M.push(0x1e00); M.pc = S["start"]; n = 0
while M.pc != 0x1e00:
    M.step(); n += 1
    if n % 5000 == 0 and M.rl(S['stenchip']) == S['stenimg']: M.wl(S['stenchip'], IMGCHIP)
    if n > 200_000_000: raise RuntimeError('runaway')
print('instructions', n, 'VBLs', M.vbls)
print(''.join(out))
# the 3 screens' history (the last configuration's view): the lines erased leave nothing; the 3D views' boxes are
# where their last frames were
if M.rw(S['scene']) == 0:
    for b in range(3):
        M.ww(S['buf'], b); M.wl(S['drawscr'], M.rl(S['scrs'] + 4 * b))
        M.A[7] = 0x40000; M.push(0x1e00); M.pc = S['erase_old']
        while M.pc != 0x1e00: M.step()
        base = M.rl(S['scrs'] + 4 * b)
        print('screen', b, 'lines', M.rw(S['hcount'] + 2 * b), 'left after erasing:', sum(1 for x in M.mem[base:base + 32000] if x))
# the copper lists (the model runs no copper): each one's moves played - its screen's 4 plane pointers (40 bytes
# apart), the modulos, the mode, the 16 colours - and its end
bad = 0
for k in range(3):
    cop, scr = M.rl(S['cops'] + 4 * k), M.rl(S['scrs'] + 4 * k)
    reg = {}; a = cop
    for n in range(100):
        w0, w1 = M.rw(a), M.rw(a + 2); a += 4
        if (w0, w1) == (0xffff, 0xfffe): break
        if w0 & 1: break                                 # (a wait: the rasters' changes follow - the effects' lists)
        reg[w0] = w1
    planes = [(reg.get(0xe0 + 4 * p, -1) << 16) | reg.get(0xe2 + 4 * p, -1) for p in range(4)]
    want = [scr + 40 * p for p in range(4)]
    cols = [reg.get(0x180 + 2 * c) for c in range(16)]
    z = M.rl(S['zplanes']); p56 = [(reg.get(0xf0 + 4 * p, -1) << 16) | reg.get(0xf2 + 4 * p, -1) for p in range(2)]
    zero = all(M.rb(z + i) == 0 for i in range(0, 32000, 7))
    ok = (planes == want and reg.get(0x108) == 120 and reg.get(0x10a) == 120 and reg.get(0x100) in (0x4200, 0x6200)
          and None not in cols and p56 == [z, z + 40] and zero)
    print('  planes 5, 6 (EHB):', [hex(p) for p in p56], 'blank' if zero else 'NOT BLANK', '- the last configuration\'s BPLCON0 $%04x' % reg.get(0x100, 0))
    bad += not ok
    print('copper list %d: planes %s, modulos %s %s, BPLCON0 $%04x, COLOR00 $%03x, colours %d: %s'
          % (k, 'right' if planes == want else [hex(p) for p in planes], reg.get(0x108), reg.get(0x10a), reg.get(0x100, 0),
             cols[0] or 0, sum(c is not None for c in cols), 'OK' if ok else 'WRONG'))
print('copper', 'OK' if not bad else 'WRONG')
