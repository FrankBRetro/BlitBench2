"""HSJAG's theory: what a real Jaguar should manage, worked out from the Technical Reference (rev. 8) - no emulator
times the blitter or the bus. System clock 26.59 MHz (PAL); a vertical blank 531,800 clocks; the 68000 at half that.
DRAM: a page-mode transfer 2 clocks; a new row 3-7 more (R, the range shown); the blitter turns from read to write in
1. The blitter holds the bus for a whole blit, so the 68000 and the GPU's next external access wait for it: a
sprite costs its feed plus its blit, one after the other. The Object Processor fetches the picture every line (its
priority is above the blitter's, the CPU's and the GPU's).
(C) 2026 Francis C Bullen - MIT licence"""
import re, sys, os
import numpy as np
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import hsjag as H

VBL = 531800                                    # clocks a PAL frame (26.59 MHz / 50)
LINE = 1702

def blit_cost(W, Hh, offs, R):
    """one sprite's blit: a row is nphr phrases, each a source read, a destination read and a write (the sprite and
    the screen in different DRAM rows: a new row for the source and again for the destination), then the outer
    loop's two pointer updates and its start; and the blit's own start"""
    per_ph = (2 + R) + (2 + R) + (2 + 1)
    nph = np.mean([H.nphr(o, W) for o in offs])
    return 6 + Hh * (nph * per_ph + 3)
def restore_cost(R):
    """the picture restored: 7680 phrases, each a read (BGPIC) and a write (the screen): new rows each way"""
    return 7680 * ((2 + R) + (2 + R) + 1)
def op_picture():
    """the OP's fetch of the 320-pixel picture each of 240 lines (header, 40 phrases, written back): bus time lost"""
    return 240 * (5 + 4 + 40 * 2 + 7)
GPU_FEED = 45                                   # the GPU's loop: an external load (~10), ~25 instructions, 7 register stores
M68_FEED = 314 * 2                              # act_b's loop: 314 68000 cycles (counted below), two clocks each
GPU_OPADD = 80                                  # g_opadd: an external load, ~45 instructions, 4 external stores

# ---------------------------------------------------------------- the 68000's cycles (the compiled sprites)
def m68_cycles(line):
    """68000 cycles of one generated move (compiled sprites: move.b/w/l d6 or #imm to d16(a1) or (a1)), or rts"""
    m = re.match(r'\tmove\.([bwl])\t(d6|#\$[0-9a-f]+),(.+)', line)
    if not m: return 16 if line.strip() == 'rts' else 0
    sz, src, dst = m.groups()
    ind = dst == '(a1)'
    if src == 'd6': return {'b': 8, 'w': 8, 'l': 12}[sz] + (0 if ind else 4)
    return {'b': 12, 'w': 12, 'l': 20}[sz] + (0 if ind else 4)
C_LOOP = 212                                    # act_c's loop around each routine (counted from its code)
def cpu_costs(kind):
    """68000 cycles of each compiled routine (frame, parity)"""
    code = H.compiled(kind).split('\n'); cost = {}; cur = None
    for l in code:
        m = re.match(r'(cs_\w+):', l)
        if m: cur = m.group(1); cost[cur] = 0; continue
        if cur: cost[cur] += m68_cycles(l)
        if l.strip() == 'rts': cur = None
    return cost

def items_stats(lst):
    fn, P, L, stride, grp = H.LST[lst]
    xs, fs = [], []
    for t in range(P):
        for x, y, f, lev in fn(t): xs.append(x); fs.append(f)
    return np.array(xs), np.array(fs)

def model(R=5):
    out = []
    fixed_blit = restore_cost(R) + op_picture() + 8000          # (+ the 68000's frame: digits, the walk)
    for i, (s, lst, m, nm) in enumerate(H.TESTS):
        sp = H.SPR[s]; W, Hh = sp['W'], sp['H']
        xs, fs = items_stats(lst)
        offs = xs & 7
        b = blit_cost(W, Hh, offs, R)
        if m == 'g': per = b + GPU_FEED; fixed = fixed_blit
        elif m == 'b': per = b + M68_FEED; fixed = fixed_blit
        elif m == 'c':
            cc = cpu_costs(s); nfr = 1 if s == 'NF' else 4
            per = 2 * (C_LOOP + np.mean([cc['cs_%s_%d_%d' % (s, min(f, nfr - 1), x & 1)] for f, x in zip(fs, xs)]))
            fixed = fixed_blit
        else:
            per = GPU_OPADD; fixed = op_picture() + 8000 + 13 * 60
        counts = [max(0, int((n * VBL - fixed) / per)) for n in range(1, 6)]
        out.append((i, nm, per, counts))
    return out

if __name__ == '__main__':
    for R in (3, 5, 7):
        print('R =', R, '(a new DRAM row: clocks)')
        for i, nm, per, c in model(R): print('%2d %-30s %7.0f clocks a sprite  %s' % (i, nm, per, c))
        print()

def op_line_counts():
    """the OP tests' modelled per-line limit as a sprite count: the most levels whose every frame fits, as the count
    the runner shows at that level (the fewest over the loop's frames: a test ends at the first frame that fails)"""
    out = {}
    for s, lst, nm in H.KINDS:
        lim, cache = H.op_limit(s, lst)
        fn, P, L, stride, _ = H.LST[lst]
        out[s] = (lim, min(len(H.walk_items(fn, P, L, stride, t, lim, cache)) for t in range(P)) if lim >= 0 else 0,
                  max(len(H.walk_items(fn, P, L, stride, t, lim, cache)) for t in range(P)) if lim >= 0 else 0)
    return out
if __name__ == '__main__':
    print('OP line limit (levels, sprites min-max over the loop):', op_line_counts())
