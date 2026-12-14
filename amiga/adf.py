# A bootable AmigaDOS (OFS) floppy image for a real A500: the boot block (Kickstart 1.3's DOS boot code), the root,
# the folders and files given, the bitmap. adf.py OUT.adf LABEL file=path ... (a name with / goes in a folder)
import struct, sys

BS, NB, ROOT, BM = 512, 1760, 880, 881
def be(b, off, v): struct.pack_into('>I', b, off, v & 0xffffffff)
def csum_hdr(b):                           # header blocks: the longs add up to 0 (checksum at +20)
    be(b, 20, 0); be(b, 20, -sum(struct.unpack('>128I', b)))
def csum_data(b): csum_hdr(b)              # OFS data blocks: the same, at +20
def hashname(n):
    h = len(n)
    for c in n.upper(): h = (h * 13 + ord(c)) & 0x7ff
    return h % 72
def bcpl(b, off, s, maxlen):
    s = s.encode('latin-1')[:maxlen]; b[off] = len(s); b[off + 1:off + 1 + len(s)] = s

BOOT = bytes.fromhex(                      # lea dosname(pc),a1; jsr -96(a6) FindResident; tst.l d0; beq.s .e;
    '43fa0018'  # lea 24(pc),a1
    '4eaeffa0'  # jsr -96(a6)
    '4a80'      # tst.l d0
    '670a'      # beq.s +10
    '2040'      # movea.l d0,a0
    '20680016'  # movea.l 22(a0),a0
    '7000'      # moveq #0,d0
    '4e75'      # rts
    '70ff'      # moveq #-1,d0
    '4e75'      # rts
) + b'dos.library\0'

class ADF:
    def __init__(s, label):
        s.d = bytearray(BS * NB); s.used = {0, 1, ROOT, BM}; s.next = ROOT + 2; s.label = label
        s.dirs = {'': ROOT}; s.children = {ROOT: []}
    def alloc(s):
        if len(s.used) >= NB: raise SystemExit('adf.py: the files do not fit on a floppy (880K)')
        while s.next in s.used:
            s.next += 1
            if s.next >= NB: s.next = 2
        s.used.add(s.next); return s.next
    def blk(s, n): return memoryview(s.d)[n * BS:(n + 1) * BS]
    def mkdir(s, path):
        if path in s.dirs: return s.dirs[path]
        parent = s.mkdir(path.rsplit('/', 1)[0] if '/' in path else '')
        name = path.rsplit('/', 1)[-1]; n = s.alloc(); b = bytearray(BS)
        be(b, 0, 2); be(b, 4, n); bcpl(b, 0x1b0, name, 30); be(b, 0x1f4, parent); be(b, 0x1fc, 2)
        s.d[n * BS:(n + 1) * BS] = b; s.dirs[path] = n; s.children[n] = []; s.children[parent].append((name, n))
        return n
    def add(s, path, data):
        parent = s.mkdir(path.rsplit('/', 1)[0]) if '/' in path else ROOT
        name = path.rsplit('/', 1)[-1]
        hdr = s.alloc()
        chunks = [data[i:i + 488] for i in range(0, len(data), 488)] or [b'']
        blocks = [s.alloc() for _ in chunks] if data else []
        for i, (bn, ch) in enumerate(zip(blocks, chunks)):          # OFS data blocks
            b = bytearray(BS); be(b, 0, 8); be(b, 4, hdr); be(b, 8, i + 1); be(b, 12, len(ch))
            be(b, 16, blocks[i + 1] if i + 1 < len(blocks) else 0); b[24:24 + len(ch)] = ch; csum_data(b)
            s.d[bn * BS:(bn + 1) * BS] = b
        groups = [blocks[i:i + 72] for i in range(0, len(blocks), 72)] or [[]]
        ext = [s.alloc() for _ in groups[1:]]
        def fill(b, g):
            for k, bn in enumerate(g): be(b, 0x18 + (71 - k) * 4, bn)    # (in reverse order)
            be(b, 8, len(g))
        b = bytearray(BS); be(b, 0, 2); be(b, 4, hdr); fill(b, groups[0])
        be(b, 16, blocks[0] if blocks else 0); be(b, 0x144, len(data)); bcpl(b, 0x1b0, name, 30)
        be(b, 0x1f4, parent); be(b, 0x1f8, ext[0] if ext else 0); be(b, 0x1fc, -3)
        s.d[hdr * BS:(hdr + 1) * BS] = b
        for k, en in enumerate(ext):                                  # extension blocks: the rest of the pointers
            e = bytearray(BS); be(e, 0, 16); be(e, 4, en); fill(e, groups[k + 1])
            be(e, 0x1f4, hdr); be(e, 0x1f8, ext[k + 1] if k + 1 < len(ext) else 0); be(e, 0x1fc, -3)
            csum_hdr(e); s.d[en * BS:(en + 1) * BS] = e
        s.children[parent].append((name, hdr))
    def finish(s):
        for dn, kids in s.children.items():                          # the hash tables, chains through next_hash
            table = {}
            for name, n in kids:
                h = hashname(name)
                if h in table:
                    last = table[h]
                    while struct.unpack_from('>I', s.d, last * BS + 0x1f0)[0]:
                        last = struct.unpack_from('>I', s.d, last * BS + 0x1f0)[0]
                    be(s.blk(last), 0x1f0, n)
                else: table[h] = n
            if dn == ROOT: continue
            for h, n in table.items(): be(s.blk(dn), 0x18 + h * 4, n)
        r = bytearray(BS); be(r, 0, 2); be(r, 12, 72)
        table = {}
        for name, n in s.children[ROOT]:
            table.setdefault(hashname(name), n)
        for h, n in table.items(): be(r, 0x18 + h * 4, n)
        be(r, 0x138, -1); be(r, 0x13c, BM); bcpl(r, 0x1b0, s.label, 30); be(r, 0x1fc, 1)
        s.d[ROOT * BS:(ROOT + 1) * BS] = r
        for n in [ROOT] + [v for v in s.dirs.values() if v != ROOT] + \
                 [n for kids in s.children.values() for _, n in kids]:
            b = bytearray(s.blk(n)); csum_hdr(b); s.d[n * BS:(n + 1) * BS] = b
        bm = bytearray(BS)                                           # the bitmap: 1 = free, blocks 2..1759
        for blkn in range(2, NB):
            if blkn not in s.used:
                i = blkn - 2; struct.pack_into('>I', bm, 4 + (i // 32) * 4,
                                               struct.unpack_from('>I', bm, 4 + (i // 32) * 4)[0] | (1 << (i % 32)))
        be(bm, 0, 0); be(bm, 0, -sum(struct.unpack('>128I', bm)))
        s.d[BM * BS:(BM + 1) * BS] = bm
        bb = bytearray(1024); bb[0:4] = b'DOS\0'; be(bb, 8, ROOT); bb[12:12 + len(BOOT)] = BOOT
        t = 0
        for (v,) in struct.iter_unpack('>I', bb):
            t += v
            if t > 0xffffffff: t = (t + 1) & 0xffffffff
        be(bb, 4, ~t)
        s.d[0:1024] = bb
        return bytes(s.d)

if __name__ == '__main__':
    out, label = sys.argv[1], sys.argv[2]
    d = ADF(label)
    for arg in sys.argv[3:]:
        name, path = arg.split('=', 1); d.add(name, open(path, 'rb').read())
    open(out, 'wb').write(d.finish())
    print(out, 'written')
