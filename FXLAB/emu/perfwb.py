# a frame's cost: CPU instructions inside the effect's frame routine, blitter bus accesses (x 4 cycles)
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import m68k
from m68k import Machine
from syms import prg_syms
acc = [0]; cat = {}
orig = m68k.Blitter.run
def run(s):
    r = s.r; lop = r['op'] & 15; hop = r['hop'] & 3; sm = r['ctrl'] & 0x20
    w = (r['xc'] or 65536) * r['yc']
    ns = bool(lop not in (0, 5, 10, 15) and ((hop & 2) or (hop == 1 and sm)))
    nd = bool(lop not in (0, 3, 12, 15))
    acc[0] += w * (1 + ns + nd); cat[(hop, lop, sm)] = cat.get((hop, lop, sm), 0) + w * (1 + ns + nd)
    orig(s)
m68k.Blitter.run = run
data = open('../FXLAB.PRG', 'rb').read(); S = prg_syms(data)
name, f0, f1 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
import fx_list
k = [f['name'] for f in fx_list.FX].index(name)
M = Machine(); M.load_prg(data); poked = False
entry = M.text + S[[f for f in fx_list.FX if f['name'] == name][0]['frame']]; sw = M.text + S['swap']
inside = False; ins = 0; frames = 0; a0 = None
while True:
    M.step()
    if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], k); M.ww(M.text + S['skip'], 1); poked = True
    if poked and M.rw(M.text + S['fxi']) == k:
        ft = M.rw(M.text + S['ft'])
        if f0 <= ft < f1:
            if M.pc == entry: inside = True; frames += 1
            if M.pc == sw: inside = False
            if inside: ins += 1
            if a0 is None: a0 = acc[0]; cat.clear()
        if ft >= f1: break
print('%s frames %d-%d: CPU %d instructions a frame, blitter %d accesses (~%d cycles) a frame' % (name, f0, f1, ins // frames, (acc[0] - a0) // frames, 4 * (acc[0] - a0) // frames))
print({k: v // frames for k, v in sorted(cat.items(), key=lambda x: -x[1])})
