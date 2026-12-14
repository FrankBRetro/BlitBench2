# the report's effects in the emulator (a short build: BTICKS 40, pages 10 VBLs): from config argv[2], saving a frame of each
import sys, os, time; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
from m68k import Machine, BusError, AddrError, CPUException, Exit
from syms import prg_syms
from PIL import Image
import gen_report as G
prg = sys.argv[1]; start = int(sys.argv[2]); stop = int(sys.argv[3])
data = open(prg, 'rb').read(); S = prg_syms(data)
M = Machine(blitter=os.environ.get("NOBLT") is None); M.load_prg(data); M.filedir = '/tmp'
M.keys = [(0, 0x13)]
M.frames = lambda: 0
t0 = time.time(); last = -1; poked = False; shot = set()
try:
    while M.icount < 3_000_000_000:
        try: M.step()
        except BusError as e:                          # (no blitter: the probe's bus error to its handler)
            if 'ff8a' not in str(e) or os.environ.get('NOBLT') is None: raise
            if M.pc - M.text > 0x400: raise
            M.pc = M.rl(8); continue
        if M.icount % 200_000: continue
        on = M.rw(M.text + S['bench']); b = M.rw(M.text + S['bcfg'])
        if on and not poked: M.ww(M.text + S['bcfg'], start - 1); poked = True; continue
        if b != last:
            print('config', b, G.CFG[b % G.NC]['view'], G.CFG[b % G.NC]['a'], '%.0fs' % (time.time() - t0), flush=True); last = b
        if b >= stop: break
        if b not in shot and M.rw(M.text + S['bwarm']) == 0 and not M.rw(M.text + S['showin']):
            shot.add(b); Image.fromarray(M.screen_rgb()[1]).save('/tmp/bfx%03d.png' % b)
except (BusError, AddrError, CPUException, Exit) as e:
    print('STOP', e, hex(M.pc - M.text))
for r in range(start - 1, stop):
    a = M.text + S['results'] + r * 16
    print(r, G.CFG[r % G.NC]['a'], [M.rl(a + 4 * k) for k in range(4)])
