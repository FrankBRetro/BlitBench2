"""LZ4 block compression (the LZ4 block format: tokens of literal / match lengths, 16-bit offsets), pure Python: hash
chains (a few candidates each) and one step of lazy matching. decompress() is the reference the 68000 decoder must match."""
def compress(d, depth=32):
    n = len(d); out = bytearray(); head = {}; prev = [0] * n
    def h(i): return d[i:i + 4]
    def best(i):
        bl, bo = 0, 0; j = head.get(h(i), -1); k = depth
        lim = n - 5                                  # (the last 5 bytes: literals, as LZ4 requires)
        while j >= 0 and i - j <= 65535 and k:
            if d[j + bl:j + bl + 1] == d[i + bl:i + bl + 1] if i + bl < lim else False:
                l = 0
                while i + l < lim and d[j + l] == d[i + l]: l += 1
                if l > bl: bl, bo = l, i - j
            j = prev[j]; k -= 1
        return (bl, bo) if bl >= 4 else (0, 0)
    def ins(i):
        if i + 4 <= n: k = h(i); prev[i] = head.get(k, -1); head[k] = i
    i = 0; lit = 0
    def emit(lit_start, lit_len, ml, off):
        t = min(lit_len, 15) << 4 | (min(ml - 4, 15) if ml else 0)
        out.append(t)
        if lit_len >= 15:
            r = lit_len - 15
            while r >= 255: out.append(255); r -= 255
            out.append(r)
        out.extend(d[lit_start:lit_start + lit_len])
        if ml:
            out.extend((off & 255, off >> 8))
            if ml - 4 >= 15:
                r = ml - 4 - 15
                while r >= 255: out.append(255); r -= 255
                out.append(r)
    ls = 0
    while i < n - 12:
        ml, off = best(i)
        if ml:
            ml2, off2 = best(i + 1) if i + 1 < n - 12 else (0, 0)
            if ml2 > ml + 1: ins(i); i += 1; continue
            emit(ls, i - ls, ml, off)
            for k in range(i, i + ml): ins(k)
            i += ml; ls = i
        else: ins(i); i += 1
    emit(ls, n - ls, 0, 0)
    return bytes(out)

def decompress(c, n):
    o = bytearray(); i = 0
    while i < len(c):
        t = c[i]; i += 1; l = t >> 4
        if l == 15:
            while True:
                b = c[i]; i += 1; l += b
                if b != 255: break
        o += c[i:i + l]; i += l
        if i >= len(c): break
        off = c[i] | c[i + 1] << 8; i += 2; ml = (t & 15) + 4
        if t & 15 == 15:
            while True:
                b = c[i]; i += 1; ml += b
                if b != 255: break
        for _ in range(ml): o.append(o[-off])
    assert len(o) == n
    return bytes(o)
