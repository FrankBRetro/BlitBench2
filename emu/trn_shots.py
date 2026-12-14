# the transition into config argv[2]: the screen shown at each of its steps (a sheet), and the last one's pixels counted
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
from m68k import Machine
from syms import prg_syms
from PIL import Image
import numpy as np
data = open(sys.argv[1], 'rb').read(); S = prg_syms(data); start = int(sys.argv[2])
M = Machine(); M.load_prg(data); M.filedir = '/tmp'; M.keys = [(0, 0x13)]; M.frames = lambda: 0
poked = False; shots = []; lastv = M.vbls; intr = False
while M.icount < 2_000_000_000:
    M.step()
    if M.icount % 5000: continue
    if not poked:
        if M.rw(M.text + S['bench']): M.ww(M.text + S['bcfg'], start - 1); poked = True
        continue
    pc = M.pc - M.text
    if S['transit'] <= pc < S['tr_ht'] and M.vbls != lastv:
        lastv = M.vbls; shots.append(M.screen_rgb()[1].copy()); intr = True
    elif intr and not (S['transit'] <= pc < S['fade_pal'] + 200) and M.rw(M.text + S['bcfg']) >= start: break
print('shots', len(shots))
W = Image.new('RGB', (320 * 4, 200 * ((len(shots) + 3) // 4)))
for i, s in enumerate(shots): W.paste(Image.fromarray(s).resize((320, 200)), ((i % 4) * 320, (i // 4) * 200))
W.save('/tmp/trn_sheet.png')
print('lit pixels in the last shot (rows 0-191):', int((shots[-1][:192].sum(axis=2) > 0).sum()))
