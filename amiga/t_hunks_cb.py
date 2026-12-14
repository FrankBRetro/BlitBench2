# The hunk executable read back as AmigaDOS's LoadSeg would: each hunk put somewhere (here at scattered addresses,
# the chip one below 512K), the relocations added; then compared with the program assembled straight at those places
# (the raw image at org 0, each hunk's longs that are relocations moved by its target hunk's new base).
import struct, os, sys, random
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import build
import gen_cbami; exe, raw, rel, sizes = build.build(gen_cbami.source)
L = lambda b, o: struct.unpack('>I', b[o:o + 4])[0]
assert L(exe, 0) == 0x3f3 and L(exe, 4) == 0
N = L(exe, 8); first, last = L(exe, 12), L(exe, 16); o = 20
hs = []
for k in range(N): hs.append(L(exe, o)); o += 4
hunks = []; relocs = []
for k in range(N):
    t = L(exe, o); n = L(exe, o + 4); assert t in (0x3e9, 0x3ea) and n == hs[k] & 0x3fffffff
    data = bytearray(exe[o + 8:o + 8 + 4 * n]); o += 8 + 4 * n
    rl = []
    if L(exe, o) == 0x3ec:
        o += 4
        while True:
            c = L(exe, o); o += 4
            if not c: break
            tgt = L(exe, o); o += 4
            for _ in range(c): rl.append((L(exe, o), tgt)); o += 4
    assert L(exe, o) == 0x3f2; o += 4
    hunks.append(data); relocs.append(rl)
assert o == len(exe)
random.seed(5)
bases = [0x200000 + k * 0x100000 + random.randrange(0, 0x1000) * 4 for k in range(N)]
for k in range(N):
    if hs[k] & 0x40000000: bases[k] = 0x40000                              # (chip)
for k in range(N):
    for off, t in relocs[k]:
        v = L(hunks[k], off) + bases[t]; hunks[k][off:off + 4] = struct.pack('>I', v)
# the expected: the raw image's hunks, its relocations' values moved from org 0 to the new bases
starts = [0]; acc = 0
for k in range(N - 1): acc += len(hunks[k]); starts.append(None)
import re
(_, syms) = build.asm(0, '/tmp/ami_h.bin', gen_cbami.source)
marks = sorted(v for nm, v in syms.items() if re.match(r'hk_\d+_(any|chip)$', nm)); starts = [0] + marks
ends = starts[1:] + [len(raw)]
exp = [bytearray(raw[a:b]) for a, b in zip(starts, ends)]
def hunk_of(a): return next(k for k in range(N) if starts[k] <= a < ends[k])
for j in rel:
    v = L(raw, j); t = hunk_of(v); s = hunk_of(j)
    exp[s][j - starts[s]:j - starts[s] + 4] = struct.pack('>I', v - starts[t] + bases[t])
ok = all(bytes(hunks[k][:len(exp[k])]) == bytes(exp[k]) for k in range(N))
print('hunks', N, 'sizes', sizes, 'relocations', sum(len(r) for r in relocs), 'loaded == expected:', ok)
print('chip hunks:', [k for k in range(N) if hs[k] & 0x40000000])
