# the show (BLTBNCHS.INF) in the emulator: screenshots of its first pages and tests
import sys, os; sys.path.insert(0, '.'); sys.path.insert(0, '..')
import numpy as np
from PIL import Image
from m68k import Machine, BusError, AddrError, CPUException, Exit
from syms import prg_syms
prg, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
data = open(prg, 'rb').read(); S = prg_syms(data)
M = Machine(); M.load_prg(data); M.files = {'BLTBNCHS.INF'}
def shot(name):
    raw = np.frombuffer(bytes(M.mem[M.vbase:M.vbase + 32000]), dtype='>u2').reshape(200, 20, 4)
    bits = np.unpackbits(raw.astype('>u2').view(np.uint8).reshape(200, 20, 4, 2).transpose(2, 0, 1, 3).reshape(4, 200, 40), axis=2)
    idx = sum(bits[p].astype(int) << p for p in range(4))
    pal = [((c >> 8 & 7) << 1 | (c >> 11 & 1), (c >> 4 & 7) << 1 | (c >> 7 & 1), (c & 7) << 1 | (c >> 3 & 1)) for c in M.palette]
    Image.fromarray(np.array([[v * 17 for v in p] for p in pal], np.uint8)[idx]).resize((640, 400), Image.NEAREST).save('%s/%s.png' % (out, name))
seen = set()
try:
    while M.icount < int(sys.argv[3]):
        M.step()
        if M.icount % 20000 == 0:
            i, intro = M.rw(M.text + S['showi']), M.rw(M.text + S['showin'])
            k = (i, intro)
            if k not in seen and M.vbls > 3:
                seen.add(k); print('show', i, 'page' if intro else 'test', M.vbls, flush=True)
            if (i, intro, 'shot') not in seen and M.vbls - 0 > 0:
                pass
            t0 = M.rl(M.text + S['showt0'])
            nm = 'show_%02d_%s' % (i, 'page' if intro else 'test')
            if M.vbls - t0 >= (60 if intro else 200) and nm not in seen: seen.add(nm); shot(nm)
except (BusError, AddrError, CPUException, Exit) as e:
    print('STOP', e, hex(M.pc - M.text))
