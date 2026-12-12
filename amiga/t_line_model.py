# the model's line mode against a plain Bresenham (one plane, OR), all octants; SING: one dot a row
import random, numpy as np
from amodel import AMachine
def setup_line(M, base, x0, y0, x1, y1, lf=0xca, sing=False, row=40):
    dx, dy = x1 - x0, y1 - y0
    adx, ady = abs(dx), abs(dy)
    if adx >= ady: L, S, sud = adx, ady, 16; aul = 4 if dx < 0 else 0; sul = 8 if dy < 0 else 0
    else: L, S, sud = ady, adx, 0; aul = 4 if dy < 0 else 0; sul = 8 if dx < 0 else 0
    err = 4 * S - 2 * L
    con1 = 1 | sud | aul | sul | (2 if sing else 0) | (0x40 if err < 0 else 0)
    addr = base + y0 * row + (x0 >> 4) * 2
    W = lambda o, v: M.ww(0xdff000 + o, v & 0xffff)
    W(0x40, ((x0 & 15) << 12) | 0xb00 | lf); W(0x42, con1)
    W(0x44, 0xffff); W(0x46, 0xffff); W(0x74, 0x8000); W(0x72, 0xffff)
    W(0x64, 4 * (S - L)); W(0x62, 4 * S); W(0x60, row); W(0x66, row)
    W(0x50, 0); W(0x52, err)
    W(0x48, addr >> 16); W(0x4a, addr); W(0x54, addr >> 16); W(0x56, addr)
    W(0x58, ((L + 1) << 6) | 2)
def ref(x0, y0, x1, y1):
    pts = []
    dx, dy = x1 - x0, y1 - y0; sx_, sy_ = (1 if dx >= 0 else -1), (1 if dy >= 0 else -1)
    adx, ady = abs(dx), abs(dy)
    if adx >= ady:
        e = 2 * ady - adx; y = y0
        for i in range(adx + 1):
            pts.append((x0 + i * sx_, y))
            if e >= 0: y += sy_; e += 2 * (ady - adx)
            else: e += 2 * ady
    else:
        e = 2 * adx - ady; x = x0
        for i in range(ady + 1):
            pts.append((x, y0 + i * sy_))
            if e >= 0: x += sx_; e += 2 * (adx - ady)
            else: e += 2 * adx
    return pts
M = AMachine(); base = 0x10000; random.seed(3); bad = 0
for k in range(300):
    x0, y0, x1, y1 = [random.randint(0, 319), random.randint(0, 199), random.randint(0, 319), random.randint(0, 199)]
    M.mem[base:base + 8000] = bytes(8000)
    setup_line(M, base, x0, y0, x1, y1)
    img = np.unpackbits(np.frombuffer(bytes(M.mem[base:base + 8000]), np.uint8).reshape(200, 40), axis=1)
    want = np.zeros((200, 320), np.uint8)
    for x, y in ref(x0, y0, x1, y1): want[y, x] = 1
    if (img != want).any(): bad += 1
print('lines 300, differing', bad)
