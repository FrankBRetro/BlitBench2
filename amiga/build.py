# BlitBench 2: ami.s assembled twice (at 0 and at $100000) - the longs that differ are the relocations - then written
# as an AmigaDOS executable in hunks: the code (any memory: the screens are allocated in chip RAM), the frames
# (each a HUNK_DATA, any memory), the stencils' images (chip); each with its HUNK_RELOC32 and HUNK_END. Also the boot folder for FS-UAE / a disk: BlitBench 2, s/startup-sequence, RunBlitBench.
import os, re, struct, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import gen_ami
import shutil
RMAC = os.environ.get('RMAC') or shutil.which('rmac') or '/tmp/rmacb/rmac/rmac'
def asm(org, out, source=None):
    src = os.path.join(here, 'ami_%x.s' % org)
    open(src, 'w').write((source or gen_ami.source)(org))
    lst = out + '.lst'
    r = subprocess.run([RMAC, '-fr', '-o', out, '-l*' + lst, src], capture_output=True, text=True)
    if r.returncode or 'rror' in r.stdout + r.stderr: print(r.stdout, r.stderr); sys.exit(1)
    syms = {}
    for ln in open(lst, errors='replace'):
        for nm, v, t in re.findall(r'(\S+) ([0-9A-F]{16})  ([tadb])', ln): syms[nm] = int(v, 16)
    return open(out, 'rb').read(), syms

def build(source=None):
    """the program in hunks: the code and its tables first (hunk 0), then each hk_<n>_<any|chip> label starts a hunk
    (the frames, the images: chip). Each hunk's relocations by the hunk they point into, as offsets in it"""
    (b0, syms), (b1, _) = asm(0, os.path.join(here, 'ami0.bin'), source), asm(0x100000, os.path.join(here, 'ami1.bin'), source)
    assert len(b0) == len(b1)
    rel = []
    i = 0
    while i < len(b0):
        if b0[i] != b1[i]:
            j = i - 1                                   # a relocated long: it differs by $100000 (its byte 1 by $10)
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
    img = bytearray(b0)
    relocs = [dict() for _ in starts]                   # [source hunk][target hunk] = [offsets]
    for j in rel:
        src, v = hunk_of(j), struct.unpack('>I', b0[j:j + 4])[0]
        t = hunk_of(v)
        img[j:j + 4] = struct.pack('>I', v - starts[t])
        relocs[src].setdefault(t, []).append(j - starts[src])
    N = len(starts)
    parts = [bytes(img[a:b]) + b'\0' * (-(b - a) % 4) for a, b in zip(starts, ends)]
    h = struct.pack('>IIIII', 0x3f3, 0, N, 0, N - 1)
    h += b''.join(struct.pack('>I', len(p) // 4 | (0x40000000 if c else 0)) for p, c in zip(parts, chip))
    for k, p in enumerate(parts):
        h += struct.pack('>II', 0x3e9 if k == 0 else 0x3ea, len(p) // 4) + p
        if relocs[k]:
            h += struct.pack('>I', 0x3ec)
            for t, offs in sorted(relocs[k].items()):
                h += struct.pack('>II', len(offs), t) + b''.join(struct.pack('>I', o) for o in offs)
            h += struct.pack('>I', 0)
        h += struct.pack('>I', 0x3f2)
    sizes = ['%d%s' % (len(p), ' chip' if c else '') for p, c in zip(parts, chip)]
    return h, b0, rel, sizes

def fastfirst():
    """FASTFIRST (fastfirst.s): position-independent, one code hunk, no relocations"""
    out = os.path.join(here, 'fastfirst.bin')
    r = subprocess.run([RMAC, '-fr', '-o', out, os.path.join(here, 'fastfirst.s')], capture_output=True, text=True)
    if r.returncode or 'rror' in r.stdout + r.stderr: print(r.stdout, r.stderr); sys.exit(1)
    b = open(out, 'rb').read(); b += b'\0' * (-len(b) % 4); n = len(b) // 4
    return struct.pack('>6I', 0x3f3, 0, 1, 0, 0, n) + struct.pack('>2I', 0x3e9, n) + b + struct.pack('>I', 0x3f2)

if __name__ == '__main__':
    # two programs: BLTBNCH2 (everything but FXLAB's effects: NOFX) and BLTBNCHF (the effects: FXONLY), each small enough for
    # a 512K chip + 512K slow A500; the boot runs one after the other. (FXONLY=1 alone: only BLTBNCHF, the boot runs it alone)
    PART = os.environ.get('PART')
    if PART is None:
        only_fx = os.environ.get('FXONLY', '') not in ('', '0')
        for part in (['fx'] if only_fx else ['cb', 'main', 'fx']):
            env = dict(os.environ, PART=part, NOFX='1' if part == 'main' else '', FXONLY='1' if part == 'fx' else '')
            r = subprocess.run([sys.executable, os.path.abspath(__file__)], env=env)
            if r.returncode: sys.exit(r.returncode)
        progs = ['BLTBNCHF'] if only_fx else ['BLTBNCHC', 'BLTBNCH2', 'BLTBNCHF']
        run = os.path.join(here, 'run'); os.makedirs(os.path.join(run, 's'), exist_ok=True)
        open(os.path.join(run, 'FASTFIRST'), 'wb').write(fastfirst())
        if not only_fx:                                 # CUBEBOB's data (BLTBNCH2 runs it first): beside the programs
            sys.path.insert(0, os.path.join(here, '..')); import cubebob
            for nm, d in cubebob.files().items():
                p = os.path.join(run, nm)
                if not os.path.exists(p) or open(p, 'rb').read() != d: open(p, 'wb').write(d)
        open(os.path.join(run, 's', 'startup-sequence'), 'w', newline='\n').write(
            '; BlitBench 2: true fast RAM first (if any), CUBEBOB, the benchmark, then its figures (BLTBNCHC.TXT, BLTBNCH2.TXT; the effects BLTBNCHF.TXT)\nFASTFIRST\n' + '\n'.join(progs) + '\n')
        open(os.path.join(run, 'RunBlitBench'), 'w', newline='\n').write(
            '; RunBlitBench - from a Shell or CLI in this folder: Execute RunBlitBench\n'
            '; The benchmark takes the machine over (CUBEBOB about 10 minutes, then about 35, then the effects), then prints its figures and writes BLTBNCHC.TXT, BLTBNCH2.TXT and BLTBNCHF.TXT.\n'
            'FASTFIRST\n' + '\n'.join(progs) + '\n')
        sys.exit(0)
    if PART == 'cb':                                    # BLTBNCHC: CUBEBOB, run first on its own (gen_cbami.py)
        import gen_cbami
    exe, raw, rel, sizes = build(gen_cbami.source if PART == 'cb' else None)
    name = {'fx': 'BLTBNCHF', 'cb': 'BLTBNCHC'}.get(PART, 'BLTBNCH2')
    run = os.path.join(here, 'run'); os.makedirs(os.path.join(run, 's'), exist_ok=True)
    open(os.path.join(run, name), 'wb').write(exe)
    print(name, len(exe), 'bytes,', len(rel), 'relocations; hunks:', ', '.join(sizes))
    sys.exit(0)
if False:
    open(os.path.join(run, 'BLTBNCH2'), 'wb').write(exe)
    open(os.path.join(run, 'FASTFIRST'), 'wb').write(fastfirst())
    open(os.path.join(run, 's', 'startup-sequence'), 'w', newline='\n').write(
        '; BlitBench 2: true fast RAM first (if any), the benchmark, then its figures (also in BLTBNCH2.TXT)\nFASTFIRST\nBLTBNCH2\n')
    open(os.path.join(run, 'RunBlitBench'), 'w', newline='\n').write(
        '; RunBlitBench - from a Shell or CLI in this folder: Execute RunBlitBench\n'
        '; The benchmark takes the machine over for about 35 minutes, then prints its figures and writes BLTBNCH2.TXT.\n'
        'FASTFIRST\nBLTBNCH2\n')
    print('BlitBench 2', len(exe), 'bytes,', len(rel), 'relocations; hunks:', ', '.join(sizes))
