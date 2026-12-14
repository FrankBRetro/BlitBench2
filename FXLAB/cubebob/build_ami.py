"""CUBEBOB for the A500: the program assembled twice (at 0 and at $100000: the longs that differ are the
relocations) and written as an AmigaDOS executable in hunks - the code and tables (any memory), the copper lists
(chip) - with the boot folder for FS-UAE (runami/: s/startup-sequence runs it). RMAC=/path/to/rmac.
(C) 2026 Francis C Bullen - MIT licence"""
import os, re, struct, subprocess, sys, shutil
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import cb_ami, cb_data as C
RMAC = os.environ.get('RMAC') or shutil.which('rmac') or '/tmp/rmacb/rmac/rmac'
if not os.path.exists(RMAC) and not shutil.which(RMAC): sys.exit('rmac not found: RMAC=/path/to/rmac')

def asm(org, bdir):
    src = os.path.join(bdir, 'cbami_%x.s' % org); out = src[:-2] + '.bin'
    open(src, 'w').write(cb_ami.source(bdir, org))
    r = subprocess.run([RMAC, '-fr', '-o', out, '-l*' + out + '.lst', src], capture_output=True, text=True)
    if r.returncode or 'rror' in r.stdout + r.stderr: print(r.stdout, r.stderr); sys.exit(1)
    syms = {}
    for ln in open(out + '.lst', errors='replace'):
        for nm, v, t in re.findall(r'(\S+) ([0-9A-F]{16})  ([tadb])', ln): syms[nm] = int(v, 16)
    return open(out, 'rb').read(), syms

def hunks(bdir):
    (b0, syms), (b1, _) = asm(0, bdir), asm(0x100000, bdir)
    assert len(b0) == len(b1)
    rel = []; i = 0
    while i < len(b0):
        if b0[i] != b1[i]:
            j = i - 1
            v0, v1 = struct.unpack('>I', b0[j:j + 4])[0], struct.unpack('>I', b1[j:j + 4])[0]
            assert v1 - v0 == 0x100000, (hex(j), hex(v0), hex(v1))
            rel.append(j); i = j + 4
        else: i += 1
    marks = sorted((v, nm) for nm, v in syms.items() if re.match(r'hk_\d+_(any|chip)$', nm))
    starts = [0] + [v for v, _ in marks]; ends = starts[1:] + [len(b0)]
    chip = [False] + [nm.endswith('chip') for _, nm in marks]
    assert all(s % 2 == 0 for s in starts)
    def hunk_of(a):
        for k in range(len(starts)):
            if starts[k] <= a < ends[k]: return k
        raise ValueError(hex(a))
    img = bytearray(b0); relocs = [dict() for _ in starts]
    for j in rel:
        src, v = hunk_of(j), struct.unpack('>I', b0[j:j + 4])[0]
        t = hunk_of(v)
        img[j:j + 4] = struct.pack('>I', v - starts[t])
        relocs[src].setdefault(t, []).append(j - starts[src])
    N = len(starts)
    parts = [bytes(img[a:b]) + b'\0' * (-(b - a) % 4) for a, b in zip(starts, ends)]
    h = struct.pack('>IIIII', 0x3f3, 0, N, 0, N - 1)
    h += b''.join(struct.pack('>I', len(p) // 4 | (0x40000000 if ch else 0)) for p, ch in zip(parts, chip))
    for k, p in enumerate(parts):
        h += struct.pack('>II', 0x3e9 if k == 0 else 0x3ea, len(p) // 4) + p
        if relocs[k]:
            h += struct.pack('>I', 0x3ec)
            for t, offs in sorted(relocs[k].items()):
                h += struct.pack('>II', len(offs), t) + b''.join(struct.pack('>I', o) for o in offs)
            h += struct.pack('>I', 0)
        h += struct.pack('>I', 0x3f2)
    return h, ['%d%s' % (len(p), ' chip' if ch else '') for p, ch in zip(parts, chip)]

if __name__ == '__main__':
    bdir = os.path.join(here, 'build'); run = os.path.join(here, 'runami')
    os.makedirs(os.path.join(run, 's'), exist_ok=True)
    h, info = hunks(bdir)
    open(os.path.join(run, 'CUBEBOB'), 'wb').write(h)
    print('CUBEBOB', info, '+ %d chip allocated (the screens, the work area), %d any (the path table)' % (64000 + C.work_size(True), C.PTAB))
    open(os.path.join(run, 's', 'startup-sequence'), 'w').write('CUBEBOB\n')
    for nm, b in C.files().items(): open(os.path.join(run, nm), 'wb').write(b)
    print('files', ', '.join(C.files()))
