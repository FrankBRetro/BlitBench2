# Files out of an OFS/FFS floppy image (your own Workbench disk), with their protection bits:
#   adf_extract.py DISK.ADF OUTDIR [dir ...]     (default: everything)
# Protection bits go into FS-UAE's .uaem files beside them, so a directory drive keeps them.
import os, struct, sys
def rd(img, n): return img[n * 512:(n + 1) * 512]
def L(b, o): return struct.unpack('>I', b[o:o + 4])[0]
def name(b): return b[0x1b1:0x1b1 + b[0x1b0]].decode('latin-1')
PROT = 'hsparwed'
def uaem(bits, days, mins, ticks):
    s = ''.join(PROT[i] if (i < 4 and bits >> (7 - i) & 1) or (i >= 4 and not bits >> (7 - i) & 1) else '-'
                for i in range(8))
    import datetime
    t = datetime.datetime(1978, 1, 1) + datetime.timedelta(days=days, minutes=mins, seconds=ticks / 50)
    return '%s %s.00\n' % (s, t.strftime('%Y-%m-%d %H:%M:%S'))
def read_file(img, hdr, ffs):
    size = L(hdr, 0x144); out = bytearray(); b = hdr
    while True:
        ptrs = [L(b, 0x18 + (71 - k) * 4) for k in range(72)]
        for p in ptrs:
            if not p: break
            d = rd(img, p)
            out += d if ffs else d[24:24 + L(d, 12)]
        ext = L(b, 0x1f8)
        if not ext: break
        b = rd(img, ext)
    return bytes(out[:size])
def walk(img, blk, path, out, ffs, want, top=True):
    d = rd(img, blk)
    for h in range(72):
        n = L(d, 0x18 + h * 4)
        while n:
            e = rd(img, n); nm = name(e); st = struct.unpack('>i', e[0x1fc:0x200])[0]
            rel = os.path.join(path, nm)
            if not top or not want or nm.lower() in want:
                dst = os.path.join(out, rel)
                if st == 2:
                    os.makedirs(dst, exist_ok=True); walk(img, n, rel, out, ffs, want, False)
                elif st == -3:
                    open(dst, 'wb').write(read_file(img, e, ffs))
                    os.chmod(dst, 0o755 if not L(e, 0x140) & 2 else 0o644)
                    open(dst + '.uaem', 'w').write(uaem(L(e, 0x140), L(e, 0x1a4), L(e, 0x1a8), L(e, 0x1ac)))
            n = L(e, 0x1f0)
def main():
    img = open(sys.argv[1], 'rb').read(); out = sys.argv[2]
    want = [w.lower() for w in sys.argv[3:]]
    if img[:3] != b'DOS': raise SystemExit('not an AmigaDOS disk')
    ffs = img[3] & 1
    os.makedirs(out, exist_ok=True)
    walk(img, 880, '', out, ffs, want)
if __name__ == '__main__': main()
