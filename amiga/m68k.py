# A small 68000 + Atari ST(E) model for testing BLTBNCH2.PRG: the CPU subset the program uses (generic EA modes,
# sizes, flags), RAM with bus errors past the end, the blitter (as Hatari's blitter.c: HOP / LOP / skew / FXSR /
# smudge / end masks), the shifter base and palette, and stubs for the TOS calls LINES makes.
import struct

class BusError(Exception): pass
class AddrError(Exception): pass
class CPUException(Exception): pass
class Exit(Exception): pass

M8, M16, M32 = 0xff, 0xffff, 0xffffffff
SZ = {1: M8, 2: M16, 4: M32}
SIGN = {1: 0x80, 2: 0x8000, 4: 0x80000000}

def sx(v, s): v &= SZ[s]; return v - (SZ[s] + 1) if v & SIGN[s] else v

class Blitter:
    def __init__(s, m):
        s.m = m; s.half = [0] * 16; s.r = {}; s.buffer = 0
        for k, v in dict(sxi=0, syi=0, src=0, em1=0, em2=0, em3=0, dxi=0, dyi=0, dst=0, xc=0, yc=0, hop=0, op=0, ctrl=0, skew=0).items(): s.r[k] = v
        s.blits = 0; s.words = 0; s.guard = None
    MAP = {0x20: ('sxi', 2), 0x22: ('syi', 2), 0x24: ('src', 4), 0x28: ('em1', 2), 0x2a: ('em2', 2), 0x2c: ('em3', 2),
           0x2e: ('dxi', 2), 0x30: ('dyi', 2), 0x32: ('dst', 4), 0x36: ('xc', 2), 0x38: ('yc', 2), 0x3a: ('hop', 1),
           0x3b: ('op', 1), 0x3c: ('ctrl', 1), 0x3d: ('skew', 1)}
    def regbytes(s):
        b = bytearray(0x3e)
        for i in range(16): struct.pack_into('>H', b, i * 2, s.half[i])
        for off, (k, n) in s.MAP.items():
            v = s.r[k] & SZ[n]
            if n == 1: b[off] = v
            elif n == 2: struct.pack_into('>H', b, off, v)
            else: struct.pack_into('>I', b, off, v)
        b[0x3c] = s.r['ctrl'] & 0xff
        return b
    def read(s, a):
        return s.regbytes()[a - 0xff8a00]
    def write(s, a, v, go=True):
        o = a - 0xff8a00; b = s.regbytes(); b[o] = v & 0xff
        for i in range(16): s.half[i] = struct.unpack_from('>H', b, i * 2)[0]
        for off, (k, n) in s.MAP.items():
            if n == 1: s.r[k] = b[off]
            elif n == 2: s.r[k] = struct.unpack_from('>H', b, off)[0]
            else: s.r[k] = struct.unpack_from('>I', b, off)[0] & 0xfffffe
        if go and o == 0x3c and v & 0x80:
            if s.r['yc']: s.run()
            else: s.r['ctrl'] &= 0x7f                 # nothing left: BUSY drops at once (the restart idiom)
    def write_word(s, a, v):                       # both bytes, then the start (as Hatari, as the chip)
        s.write(a, v >> 8, go=False); s.write(a + 1, v & 0xff, go=False)
        if a <= 0xff8a3c <= a + 1 and s.r['ctrl'] & 0x80:
            if s.r['yc']: s.run()
            else: s.r['ctrl'] &= 0x7f
    LOPS = [lambda S, D: 0, lambda S, D: S & D, lambda S, D: S & ~D, lambda S, D: S, lambda S, D: ~S & D,
            lambda S, D: D, lambda S, D: S ^ D, lambda S, D: S | D, lambda S, D: ~S & ~D, lambda S, D: ~S ^ D,
            lambda S, D: ~D, lambda S, D: S | ~D, lambda S, D: ~S, lambda S, D: ~S | D, lambda S, D: ~S | ~D,
            lambda S, D: 0xffff]
    def run(s):
        r = s.r; m = s.m; s.blits += 1
        sxi, syi, dxi, dyi = sx(r['sxi'], 2), sx(r['syi'], 2), sx(r['dxi'], 2), sx(r['dyi'], 2)
        xreset = r['xc'] or 65536; yc = r['yc'] or 65536
        hop = r['hop'] & 3; lop = r['op'] & 15; smudge = r['ctrl'] & 0x20; line = r['ctrl'] & 15
        skew = r['skew'] & 15; fxsr = r['skew'] & 0x80; nfsr = r['skew'] & 0x40
        lop_src = lop not in (0, 5, 10, 15)
        need_src = lop_src and ((hop & 2) or (hop == 1 and smudge))
        lop_dst = lop not in (0, 3, 12, 15)
        src, dst = r['src'], r['dst']
        while yc:
            xc = xreset; first = True
            if fxsr and need_src:
                s.shift(sxi); s.fetch(m.rw(src), sxi); src = (src + sxi) & 0xffffff
            while xc:
                em = r['em1'] if first else (r['em3'] if xc == 1 else r['em2'])
                last = xc == 1
                if need_src and not (nfsr and last):
                    s.shift(sxi); s.fetch(m.rw(src), sxi)
                    src = (src + (syi if last else sxi)) & 0xffffff
                elif need_src and nfsr and last:
                    src = (src + syi) & 0xffffff - 0   # (not used by LINES)
                sv = (s.buffer >> skew) & 0xffff
                if hop == 0: H = 0xffff
                elif hop == 1: H = s.half[sv & 15] if smudge else s.half[line]
                elif hop == 2: H = sv
                else: H = sv & (s.half[sv & 15] if smudge else s.half[line])
                D = m.rw(dst) if (lop_dst or em != 0xffff) else 0
                v = s.LOPS[lop](H, D) & 0xffff
                if em != 0xffff: v = (v & em) | (D & ~em & 0xffff)
                if s.guard and not any(lo <= dst < hi for lo, hi in s.guard):
                    raise BusError('BLITTER WRITE OUTSIDE THE SCREENS: $%06x (dst start $%06x, rows left %d, x left %d)' % (dst, r['dst'], yc, xc))
                m.ww(dst, v); s.words += 1
                xc -= 1; first = False
                if xc: dst = (dst + dxi) & 0xffffff
            dst = (dst + dyi) & 0xffffff
            line = (line + (1 if dyi >= 0 else -1)) & 15
            yc -= 1
        r['src'], r['dst'] = src, dst; r['yc'] = 0; r['xc'] = xreset & 0xffff
        r['ctrl'] = (r['ctrl'] & 0x60) | line
    def shift(s, sxi):
        s.buffer = (s.buffer >> 16) if sxi < 0 else (s.buffer << 16) & 0xffffffff
    def fetch(s, w, sxi):
        if sxi < 0: s.buffer |= w << 16
        else: s.buffer |= w


class Machine:
    RAM = 0x100000                                    # 1 MB
    def __init__(s, ramsize=RAM, blitter=True):
        s.ramsize = ramsize; s.mem = bytearray(ramsize); s.blt = Blitter(s) if blitter else None
        s.D = [0] * 8; s.A = [0] * 8; s.pc = 0; s.X = s.N = s.Z = s.V = s.C = 0
        s.palette = [0] * 16; s.vbase = 0; s.phys = 0xf8000
        s.icount = 0; s.vbls = 0; s.next_vbl = 20000; s.keys = []; s.hist = []
        s.writes_out = []
    # ---------------------------------------------------------------- memory
    def chk(s, a, n, write):
        a &= 0xffffff
        if n > 1 and a & 1: raise AddrError('%s odd address $%06x (size %d)' % ('write' if write else 'read', a, n))
        return a
    def rb(s, a):
        a = s.chk(a, 1, False)
        if a < s.ramsize: return s.mem[a]
        return s.io_r(a)
    def rw(s, a):
        a = s.chk(a, 2, False)
        if a + 1 < s.ramsize: return (s.mem[a] << 8) | s.mem[a + 1]
        return (s.io_r(a) << 8) | s.io_r(a + 1)
    def rl(s, a): return (s.rw(a) << 16) | s.rw(a + 2)
    protect = ()
    def wb(s, a, v):
        a = s.chk(a, 1, True)
        for lo, hi in s.protect:
            if lo <= a < hi: raise BusError('WRITE INTO PROTECTED DATA $%06x' % a)
        if a < s.ramsize:
            if a < 8: raise BusError('write $%06x (low memory)' % a)
            s.mem[a] = v & 0xff
        else: s.io_w(a, v & 0xff)
    def ww(s, a, v):
        a = s.chk(a, 2, True)
        for lo, hi in s.protect:
            if lo <= a + 1 and a < hi: raise BusError('WRITE INTO PROTECTED DATA $%06x' % a)
        if a + 1 < s.ramsize and a >= 8: s.mem[a] = (v >> 8) & 0xff; s.mem[a + 1] = v & 0xff
        elif s.blt and 0xff8a00 <= a < 0xff8a3e: s.blt.write_word(a, v & 0xffff)
        else: s.wb(a, v >> 8); s.wb(a + 1, v)
    def wl(s, a, v): s.ww(a, v >> 16); s.ww(a + 2, v)
    def io_r(s, a):
        if s.blt and 0xff8a00 <= a < 0xff8a3e: return s.blt.read(a)
        if 0xff8240 <= a < 0xff8260:
            w = s.palette[(a - 0xff8240) >> 1]; return (w >> 8) if not a & 1 else w & 0xff
        if a in (0xff8201, 0xff8203, 0xff820d): return 0
        if a in (0xff8909, 0xff890b, 0xff890d):          # the DMA sound's counter: s.dma_ctr (set by a test)
            c = getattr(s, 'dma_ctr', 0); return (c >> {0xff8909: 16, 0xff890b: 8, 0xff890d: 0}[a]) & 0xff
        if 0xff8900 <= a < 0xff8940: return getattr(s, 'dma', {}).get(a, 0)
        raise BusError('read $%06x' % a)
    def io_w(s, a, v):
        if s.blt and 0xff8a00 <= a < 0xff8a3e: return s.blt.write(a, v)
        if 0xff8240 <= a < 0xff8260:
            i = (a - 0xff8240) >> 1
            s.palette[i] = ((v << 8) | (s.palette[i] & 0xff)) if not a & 1 else ((s.palette[i] & 0xff00) | v)
            return
        if 0xff8900 <= a < 0xff8940: s.dma = getattr(s, 'dma', {}); s.dma[a] = v; return
        if a == 0xff8201: s.vbase = (s.vbase & 0x00ffff) | (v << 16); return
        if a == 0xff8203: s.vbase = (s.vbase & 0xff00ff) | (v << 8); return
        if a == 0xff820d: s.vbase = (s.vbase & 0xffff00) | v; return
        raise BusError('write $%06x' % a)
    # ---------------------------------------------------------------- loading
    def load_prg(s, data, base=0x20000):
        magic, tl, dl, bl, sl = struct.unpack('>HIIII', data[:18])
        assert magic == 0x601a
        body = data[28:28 + tl + dl]; text = base + 0x100
        s.mem[text:text + len(body)] = body
        rel = 28 + tl + dl + sl
        off = struct.unpack('>I', data[rel:rel + 4])[0]
        if off:
            p = text + off; s.wl(p, s.rl(p) + text); i = rel + 4
            while True:
                b = data[i]; i += 1
                if b == 0: break
                if b == 1: p += 254; continue
                p += b; s.wl(p, s.rl(p) + text)
        bp = base
        s.wl(bp + 8, text); s.wl(bp + 0xc, tl); s.wl(bp + 0x10, text + tl); s.wl(bp + 0x14, dl)
        s.wl(bp + 0x18, text + tl + dl); s.wl(bp + 0x1c, bl)
        s.text = text; s.bss_end = text + tl + dl + bl
        assert s.bss_end < 0xf0000
        s.A[7] = 0x1f000; s.wl(s.A[7] + 4, bp); s.pc = text
        # line-A: a font header for the 8x8 font; data: a simple test pattern font
        s.fonthdr = 0x1000; s.fontdat = 0x1200
        s.wl(s.fonthdr + 76, s.fontdat); s.ww(s.fonthdr + 80, 256)
        try:                                           # an 8x8 font drawn from a TTF (for readable screenshots)
            from PIL import Image, ImageDraw, ImageFont
            f = ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf', 9)
            for ch in range(32, 127):
                im = Image.new('1', (8, 8)); ImageDraw.Draw(im).text((0, -2), chr(ch), font=f, fill=1)
                for r in range(8):
                    s.mem[s.fontdat + r * 256 + ch] = sum(im.getpixel((x, r)) << (7 - x) for x in range(8))
        except Exception:
            for ch in range(256):
                for r in range(8): s.mem[s.fontdat + r * 256 + ch] = 0x7e if (ch > 32 and r in (1, 6)) else (0x42 if ch > 32 and 1 < r < 6 else 0)
        s.wl(0x1400 + 4, s.fonthdr)                    # the font header table (a1 after $a000)
        s.wl(0x5a0, 0x1a00); s.wl(0x1a00, 0x5f4d4348); s.wl(0x1a04, 0x00010000); s.wl(0x1a08, 0)   # _MCH: STE
        s.wl(0x4f2, 0x1c00); s.ww(0x1c02, 0x0206)                                                # TOS 2.06
        s.filedir = '.'
        s.wl(8, 0xfc0008)
        for v in range(0xc, 0x100, 4): s.wl(v, 0xfc0000 + v)
    # ---------------------------------------------------------------- EA
    def ext_word(s):
        w = s.rw(s.pc); s.pc += 2; return w
    def ea(s, mode, reg, size):
        """an EA descriptor: ('d', n) / ('a', n) / ('m', addr) / ('i', value)"""
        if mode == 0: return ('d', reg)
        if mode == 1: return ('a', reg)
        if mode == 2: return ('m', s.A[reg])
        if mode == 3:
            a = s.A[reg]; s.A[reg] = (a + (2 if size == 1 and reg == 7 else size)) & M32; return ('m', a)
        if mode == 4:
            s.A[reg] = (s.A[reg] - (2 if size == 1 and reg == 7 else size)) & M32; return ('m', s.A[reg])
        if mode == 5: return ('m', (s.A[reg] + sx(s.ext_word(), 2)) & M32)
        if mode == 6: return ('m', s.index(s.A[reg]))
        if mode == 7:
            if reg == 0: return ('m', sx(s.ext_word(), 2) & M32)
            if reg == 1: hi = s.ext_word(); return ('m', (hi << 16) | s.ext_word())
            if reg == 2: base = s.pc; return ('m', (base + sx(s.ext_word(), 2)) & M32)
            if reg == 3: base = s.pc; return ('m', s.index(base))
            if reg == 4:
                if size == 4: hi = s.ext_word(); return ('i', (hi << 16) | s.ext_word())
                v = s.ext_word(); return ('i', v & SZ[size])
        raise CPUException('bad EA %d/%d' % (mode, reg))
    def index(s, base):
        w = s.ext_word(); r = (w >> 12) & 7
        x = s.A[r] if w & 0x8000 else s.D[r]
        x = x if w & 0x800 else sx(x, 2)
        return (base + x + sx(w & 0xff, 1)) & M32
    def get(s, e, size):
        k, v = e
        if k == 'd': return s.D[v] & SZ[size]
        if k == 'a': return s.A[v] & SZ[size]
        if k == 'i': return v
        return s.rb(v) if size == 1 else (s.rw(v) if size == 2 else s.rl(v))
    def put(s, e, size, val):
        k, v = e; val &= SZ[size]
        if k == 'd': s.D[v] = (s.D[v] & ~SZ[size] & M32) | val
        elif k == 'a': s.A[v] = val if size == 4 else sx(val, 2) & M32
        elif k == 'm':
            if size == 1: s.wb(v, val)
            elif size == 2: s.ww(v, val)
            else: s.wl(v, val)
        else: raise CPUException('write to immediate')
    # ---------------------------------------------------------------- flags
    def nz(s, v, size): v &= SZ[size]; s.N = 1 if v & SIGN[size] else 0; s.Z = 1 if v == 0 else 0
    def logic(s, v, size): s.nz(v, size); s.V = s.C = 0
    def add_f(s, a, b, size, x=0):
        r = a + b + x; m = SZ[size]; sg = SIGN[size]
        res = r & m; s.C = s.X = 1 if r > m else 0
        s.V = 1 if (~(a ^ b) & (a ^ res) & sg) else 0; s.nz(res, size); return res
    def sub_f(s, a, b, size, setx=True):            # a - b
        m = SZ[size]; sg = SIGN[size]; res = (a - b) & m
        c = 1 if b > a else 0; s.C = c
        if setx: s.X = c
        s.V = 1 if ((a ^ b) & (a ^ res) & sg) else 0; s.nz(res, size); return res
    def cond(s, cc):
        N, Z, V, C = s.N, s.Z, s.V, s.C
        return [True, False, not C and not Z, C or Z, not C, C, not Z, Z, not V, V, not N, N,
                N == V, N != V, not Z and N == V, Z or N != V][cc]
    # ---------------------------------------------------------------- run
    def push(s, v, size=4):
        s.A[7] = (s.A[7] - size) & M32; s.put(('m', s.A[7]), size, v)
    def pop(s, size=4):
        v = s.get(('m', s.A[7]), size); s.A[7] = (s.A[7] + size) & M32; return v
    USP = 0
    def sr_word(s): return 0x2000 | s.X << 4 | s.N << 3 | s.Z << 2 | s.V << 1 | s.C
    def vbl_tick(s):
        s.vbls += 1; s.wl(0x466, s.rl(0x466) + 1); s.wl(0x4ba, s.rl(0x4ba) + 4)
        s.wl(0x462, s.rl(0x462) + 1)
    def step(s):
        s.icount += 1
        if s.icount >= s.next_vbl: s.next_vbl += 20000; s.vbl_tick()
        pc0 = s.pc
        if pc0 & 1: raise AddrError('odd PC $%06x' % pc0)
        op = s.ext_word()
        s.hist.append(pc0)
        if len(s.hist) > 200: del s.hist[:100]
        s.exec(op, pc0)
    def exec(s, op, pc0):
        hi = op >> 12
        if op == 0x4e75: s.pc = s.pop(); return                       # rts
        if op == 0x4e71: return                                        # nop
        if (op & 0xfff0) == 0x4e40:
            n = op & 15; vec = s.rl(0x80 + 4 * n)
            if vec < s.ramsize and n not in (1, 13, 14):              # a program's own trap: a real exception
                s.USP = s.A[7]; s.push(s.pc); s.push(s.sr_word(), 2); s.pc = vec; return
            return s.trap(n)
        if (op & 0xffc0) == 0x40c0:                                    # move from sr
            s.put(s.ea((op >> 3) & 7, op & 7, 2), 2, s.sr_word()); return
        if (op & 0xffc0) == 0x46c0:                                    # move to sr
            v = s.get(s.ea((op >> 3) & 7, op & 7, 2), 2)
            s.X, s.N, s.Z, s.V, s.C = v >> 4 & 1, v >> 3 & 1, v >> 2 & 1, v >> 1 & 1, v & 1; return
        if op == 0x007c: s.ext_word(); return                          # ori #,sr
        if op == 0x44fc:                                               # move #,ccr
            v = s.ext_word(); s.X, s.N, s.Z, s.V, s.C = v >> 4 & 1, v >> 3 & 1, v >> 2 & 1, v >> 1 & 1, v & 1; return
        if (op & 0xfec0) == 0xe4c0:                                    # roxl / roxr <ea> (memory, by 1)
            e = s.ea((op >> 3) & 7, op & 7, 2); v = s.get(e, 2)
            if op & 0x100: c = v >> 15 & 1; v = ((v << 1) | s.X) & 0xffff
            else: c = v & 1; v = (v >> 1) | (s.X << 15)
            s.X = s.C = c; s.put(e, 2, v); s.N = v >> 15 & 1; s.Z = 0 if v else 1; s.V = 0; return
        if (op & 0xfff8) == 0x4e50:                                    # link
            r = op & 7; d = sx(s.ext_word(), 2); s.push(s.A[r]); s.A[r] = s.A[7]; s.A[7] = (s.A[7] + d) & M32; return
        if (op & 0xfff8) == 0x4e58:                                    # unlk
            r = op & 7; s.A[7] = s.A[r]; s.A[r] = s.pop(); return
        if op == 0x4e73:                                               # rte
            sr = s.pop(2); s.pc = s.pop()
            s.X, s.N, s.Z, s.V, s.C = sr >> 4 & 1, sr >> 3 & 1, sr >> 2 & 1, sr >> 1 & 1, sr & 1; return
        if (op & 0xfff0) == 0x4e60:                                    # move An,usp / usp,An
            if op & 8: s.A[op & 7] = s.USP
            else: s.USP = s.A[op & 7]
            return
        if (op & 0xf000) == 0xa000: return s.linea(op)
        if hi in (1, 2, 3):                                            # move
            size = {1: 1, 3: 2, 2: 4}[hi]
            src = s.ea((op >> 3) & 7, op & 7, size); v = s.get(src, size)
            dmode, dreg = (op >> 6) & 7, (op >> 9) & 7
            if dmode == 1: s.A[dreg] = (v if size == 4 else sx(v, 2)) & M32; return    # movea
            s.put(s.ea(dmode, dreg, size), size, v); s.logic(v, size); return
        if hi == 7: v = sx(op & 0xff, 1) & M32; s.D[(op >> 9) & 7] = v; s.logic(v, 4); return   # moveq
        if hi == 6:                                                    # bra / bsr / bcc
            cc = (op >> 8) & 15; d = op & 0xff
            base = s.pc
            if d == 0: d = sx(s.ext_word(), 2)
            else: d = sx(d, 1)
            tgt = (base + d) & M32
            if cc == 1: s.push(s.pc); s.pc = tgt; return
            if cc == 0 or s.cond(cc): s.pc = tgt
            return
        if (op & 0xf0f8) == 0x50c8:                                    # dbcc
            cc = (op >> 8) & 15; base = s.pc; d = sx(s.ext_word(), 2)
            if not s.cond(cc):
                r = op & 7; v = (s.D[r] - 1) & M16; s.D[r] = (s.D[r] & 0xffff0000) | v
                if v != 0xffff: s.pc = (base + d) & M32
            return
        if (op & 0xf0c0) == 0x50c0:                                    # scc
            e = s.ea((op >> 3) & 7, op & 7, 1); s.put(e, 1, 0xff if s.cond((op >> 8) & 15) else 0); return
        if hi == 5:                                                    # addq / subq
            size = [1, 2, 4][(op >> 6) & 3]; q = (op >> 9) & 7 or 8
            mode, reg = (op >> 3) & 7, op & 7
            if mode == 1:
                s.A[reg] = (s.A[reg] + (-q if op & 0x100 else q)) & M32; return
            e = s.ea(mode, reg, size); a = s.get(e, size)
            r = s.sub_f(a, q, size) if op & 0x100 else s.add_f(a, q, size)
            s.put(e, size, r); return
        if (op & 0xf1c0) == 0x41c0:                                    # lea
            e = s.ea((op >> 3) & 7, op & 7, 4); s.A[(op >> 9) & 7] = e[1] & M32; return
        if (op & 0xffc0) == 0x4ec0:                                    # jmp
            s.pc = s.ea((op >> 3) & 7, op & 7, 4)[1]; return
        if (op & 0xffc0) == 0x4e80:                                    # jsr
            e = s.ea((op >> 3) & 7, op & 7, 4); s.push(s.pc); s.pc = e[1]; return
        if (op & 0xfff8) == 0x4840: r = op & 7; v = s.D[r]; v = ((v << 16) | (v >> 16)) & M32; s.D[r] = v; s.logic(v, 4); return
        if (op & 0xffc0) == 0x4840:                                    # pea
            e = s.ea((op >> 3) & 7, op & 7, 4); s.push(e[1] & M32); return
        if (op & 0xfff8) == 0x4880: r = op & 7; v = sx(s.D[r], 1) & M16; s.D[r] = (s.D[r] & 0xffff0000) | v; s.logic(v, 2); return
        if (op & 0xfff8) == 0x48c0: r = op & 7; v = sx(s.D[r], 2) & M32; s.D[r] = v; s.logic(v, 4); return
        if (op & 0xfb80) == 0x4880:                                    # movem
            size = 4 if op & 0x40 else 2; mask = s.ext_word(); mode, reg = (op >> 3) & 7, op & 7
            regs = [('d', i) for i in range(8)] + [('a', i) for i in range(8)]
            if op & 0x400:                                             # mem -> regs
                if mode == 3: a = s.A[reg]
                else: a = s.ea(mode, reg, size)[1]
                for i in range(16):
                    if mask >> i & 1:
                        v = s.rw(a) if size == 2 else s.rl(a)
                        v = sx(v, 2) & M32 if size == 2 else v
                        k, n = regs[i]
                        if k == 'd': s.D[n] = v
                        else: s.A[n] = v
                        a += size
                if mode == 3: s.A[reg] = a & M32
            else:
                if mode == 4:
                    a = s.A[reg]
                    for i in range(16):
                        if mask >> i & 1:
                            k, n = regs[15 - i]; a -= size
                            v = s.D[n] if k == 'd' else s.A[n]
                            if size == 2: s.ww(a, v)
                            else: s.wl(a, v)
                    s.A[reg] = a & M32
                else:
                    a = s.ea(mode, reg, size)[1]
                    for i in range(16):
                        if mask >> i & 1:
                            k, n = regs[i]; v = s.D[n] if k == 'd' else s.A[n]
                            if size == 2: s.ww(a, v)
                            else: s.wl(a, v)
                            a += size
            return
        if (op & 0xff00) in (0x4200, 0x4400, 0x4600, 0x4a00) and (op >> 6) & 3 != 3:   # clr neg not tst
            size = [1, 2, 4][(op >> 6) & 3]; e = s.ea((op >> 3) & 7, op & 7, size); kind = op & 0xff00
            if kind == 0x4a00: s.logic(s.get(e, size), size); return
            if kind == 0x4200: s.put(e, size, 0); s.logic(0, size); return
            v = s.get(e, size)
            if kind == 0x4600: r = ~v & SZ[size]; s.put(e, size, r); s.logic(r, size); return
            r = s.sub_f(0, v, size); s.put(e, size, r); return
        if (op & 0xff00) in (0x0000, 0x0200, 0x0400, 0x0600, 0x0a00, 0x0c00) and (op >> 6) & 3 != 3:   # ori andi subi addi eori cmpi
            size = [1, 2, 4][(op >> 6) & 3]
            imm = s.ext_word() & SZ[size] if size < 4 else ((s.ext_word() << 16) | s.ext_word())
            e = s.ea((op >> 3) & 7, op & 7, size); a = s.get(e, size); kind = op & 0xff00
            if kind == 0x0000: r = a | imm; s.put(e, size, r); s.logic(r, size)
            elif kind == 0x0200: r = a & imm; s.put(e, size, r); s.logic(r, size)
            elif kind == 0x0a00: r = a ^ imm; s.put(e, size, r); s.logic(r, size)
            elif kind == 0x0400: s.put(e, size, s.sub_f(a, imm, size))
            elif kind == 0x0600: s.put(e, size, s.add_f(a, imm, size))
            else: s.sub_f(a, imm, size, setx=False)
            return
        if (op & 0xf100) == 0x0100 and (op >> 3) & 7 != 1 or (op & 0xff00) == 0x0800:   # btst bchg bclr bset (Dn / #)
            kind = (op >> 6) & 3; mode = (op >> 3) & 7
            bit = (s.ext_word() & 0xff) if (op & 0xff00) == 0x0800 else s.D[(op >> 9) & 7]
            if mode == 0:
                r = op & 7; b = bit & 31; s.Z = 0 if s.D[r] >> b & 1 else 1
                if kind == 1: s.D[r] ^= 1 << b
                elif kind == 2: s.D[r] &= ~(1 << b) & M32
                elif kind == 3: s.D[r] |= 1 << b
            else:
                e = s.ea(mode, op & 7, 1); v = s.get(e, 1); b = bit & 7; s.Z = 0 if v >> b & 1 else 1
                if kind == 1: s.put(e, 1, v ^ (1 << b))
                elif kind == 2: s.put(e, 1, v & ~(1 << b))
                elif kind == 3: s.put(e, 1, v | (1 << b))
            return
        if False:
            bit = s.ext_word() & 0xff; mode = (op >> 3) & 7
            if mode == 0: s.Z = 0 if s.D[op & 7] >> (bit & 31) & 1 else 1
            else: s.Z = 0 if s.get(s.ea(mode, op & 7, 1), 1) >> (bit & 7) & 1 else 1
            return
        if (op & 0xf130) == 0xc100 and (op & 0xf1f8) in (0xc140, 0xc148, 0xc188):   # exg
            rx, ry = (op >> 9) & 7, op & 7; m = op & 0xf8
            if m == 0x40: s.D[rx], s.D[ry] = s.D[ry], s.D[rx]
            elif m == 0x48: s.A[rx], s.A[ry] = s.A[ry], s.A[rx]
            else: s.D[rx], s.A[ry] = s.A[ry], s.D[rx]
            return
        if (op & 0xf1c0) in (0xc0c0, 0xc1c0):                          # mulu / muls
            e = s.ea((op >> 3) & 7, op & 7, 2); b = s.get(e, 2); r = (op >> 9) & 7; a = s.D[r] & M16
            v = (a * b) if (op & 0x100) == 0 else (sx(a, 2) * sx(b, 2))
            v &= M32; s.D[r] = v; s.logic(v, 4); return
        if (op & 0xf1c0) == 0x81c0:                                    # divs
            e = s.ea((op >> 3) & 7, op & 7, 2); b = sx(s.get(e, 2), 2); r = (op >> 9) & 7
            if b == 0: raise CPUException('DIVIDE BY ZERO at $%06x' % pc0)
            a = sx(s.D[r], 4); q = abs(a) // abs(b); q = q if (a < 0) == (b < 0) else -q; rem = a - q * b
            if not -32768 <= q <= 32767: s.V = 1; s.C = 0; return
            s.D[r] = ((rem & M16) << 16) | (q & M16); s.nz(q & M16, 2); s.V = s.C = 0; return
        if (op & 0xf1c0) == 0x80c0:                                    # divu
            e = s.ea((op >> 3) & 7, op & 7, 2); b = s.get(e, 2); r = (op >> 9) & 7
            if b == 0: raise CPUException('DIVIDE BY ZERO at $%06x' % pc0)
            q, rem = divmod(s.D[r], b)
            if q > M16: s.V = 1; s.C = 0; return
            s.D[r] = (rem << 16) | q; s.nz(q, 2); s.V = s.C = 0; return
        if hi in (9, 13) and (op & 0x0130) == 0x0100 and (op >> 6) & 3 != 3 and (op >> 3) & 7 == 0:   # addx / subx Dy,Dx
            size = [1, 2, 4][(op >> 6) & 3]; rx, ry = (op >> 9) & 7, op & 7; m = SZ[size]
            a, b = s.D[rx] & m, s.D[ry] & m
            if hi == 13: r = a + b + s.X; c = r > m; v = ((~(a ^ b)) & (a ^ r)) & SIGN[size]
            else: r = a - b - s.X; c = r < 0; v = ((a ^ b) & (a ^ r)) & SIGN[size]
            r &= m; s.X = s.C = 1 if c else 0; s.V = 1 if v else 0; s.N = 1 if r & SIGN[size] else 0
            if r: s.Z = 0
            s.D[rx] = (s.D[rx] & ~m & M32) | r; return
        if hi in (8, 9, 11, 12, 13):                                   # or sub cmp/eor and add (+ a variants)
            r = (op >> 9) & 7; opm = (op >> 6) & 7; mode, reg = (op >> 3) & 7, op & 7
            if opm in (3, 7) and hi in (9, 11, 13):                    # suba / cmpa / adda
                size = 2 if opm == 3 else 4; v = s.get(s.ea(mode, reg, size), size)
                v = sx(v, 2) & M32 if size == 2 else v
                if hi == 13: s.A[r] = (s.A[r] + v) & M32
                elif hi == 9: s.A[r] = (s.A[r] - v) & M32
                else: s.sub_f(s.A[r], v, 4, setx=False)
                return
            size = [1, 2, 4][opm & 3]; e = s.ea(mode, reg, size)
            if hi == 11:
                if opm < 3: s.sub_f(s.D[r] & SZ[size], s.get(e, size), size, setx=False); return
                v = s.get(e, size) ^ (s.D[r] & SZ[size]); s.put(e, size, v); s.logic(v, size); return
            if opm < 3:                                                # <ea> op Dn -> Dn
                a, b = s.D[r] & SZ[size], s.get(e, size)
                if hi == 8: v = a | b; s.logic(v, size)
                elif hi == 12: v = a & b; s.logic(v, size)
                elif hi == 13: v = s.add_f(a, b, size)
                else: v = s.sub_f(a, b, size)
                s.put(('d', r), size, v); return
            a, b = s.get(e, size), s.D[r] & SZ[size]                   # Dn op <ea> -> <ea>
            if hi == 8: v = a | b; s.logic(v, size)
            elif hi == 12: v = a & b; s.logic(v, size)
            elif hi == 13: v = s.add_f(a, b, size)
            else: v = s.sub_f(a, b, size)
            s.put(e, size, v); return
        if hi == 14 and (op >> 6) & 3 != 3:                            # shifts / rotates on Dn
            size = [1, 2, 4][(op >> 6) & 3]; cnt = (op >> 9) & 7; r = op & 7
            n = (s.D[cnt] & 63) if op & 0x20 else (cnt or 8)
            left = op & 0x100; kind = (op >> 3) & 3; m = SZ[size]; sg = SIGN[size]; bits = size * 8
            v = s.D[r] & m; s.V = 0
            if n == 0: s.C = 0; s.nz(v, size); return
            for _ in range(n):
                if kind == 3:                                          # rol / ror
                    if left: c = 1 if v & sg else 0; v = ((v << 1) | c) & m
                    else: c = v & 1; v = (v >> 1) | (c << (bits - 1))
                    s.C = c
                elif kind == 1:                                        # lsl / lsr
                    if left: c = 1 if v & sg else 0; v = (v << 1) & m
                    else: c = v & 1; v >>= 1
                    s.C = s.X = c
                elif kind == 0:                                        # asl / asr
                    if left:
                        c = 1 if v & sg else 0; nv = (v << 1) & m
                        if (nv ^ v) & sg: s.V = 1
                        v = nv
                    else: c = v & 1; v = (v >> 1) | (v & sg)
                    s.C = s.X = c
                else: raise CPUException('roxl/roxr at $%06x' % pc0)
            s.D[r] = (s.D[r] & ~m & M32) | v; s.nz(v, size); return
        raise CPUException('unknown opcode $%04x at $%06x' % (op, pc0))
    # ---------------------------------------------------------------- TOS stubs
    def trap(s, n):
        sp = s.A[7]; fn = s.rw(sp)
        if n == 1:
            if fn == 0x4a: s.D[0] = 0
            elif fn == 0x20:
                arg = s.rl(sp + 2); s.D[0] = 0x1e000 if arg == 0 else 0
            elif fn == 0: raise Exit('Pterm0')
            elif fn == 0x3c:                               # Fcreate: into s.filedir
                a = s.rl(sp + 2); name = ''
                while s.mem[a]: name += chr(s.mem[a]); a += 1
                import os
                s.fh = open(os.path.join(s.filedir, name.replace('\\', '_')), 'wb'); s.D[0] = 6
            elif fn == 0x40:                               # Fwrite
                n = s.rl(sp + 4); a = s.rl(sp + 8); s.fh.write(bytes(s.mem[a:a + n])); s.D[0] = n
            elif fn == 0x3e: s.fh.close(); s.D[0] = 0      # Fclose
            elif fn == 0x48:                                                         # Malloc: a bump allocator
                n = s.rl(sp + 2); at = getattr(s, 'malloc_at', 0)
                if n == 0xffffffff: s.D[0] = 0x80000 if at else 0
                else:
                    s.D[0] = at
                    if at: s.malloc_at = (at + n + 1) & ~1
                s.D[1] = s.D[2] = 0xdeadbeef; s.A[0] = s.A[1] = s.A[2] = 0xdeadbee0   # (TOS may change d0-d2 / a0-a2)                    # Malloc (0: none)
            elif fn == 0x2a: s.D[0] = ((2026 - 1980) << 9) | (12 << 5) | 11   # Tgetdate
            elif fn == 0x2c: s.D[0] = (14 << 11) | (41 << 5)                   # Tgettime
            else: raise CPUException('GEMDOS %d' % fn)
        elif n == 13:
            if fn == 1: s.D[0] = 0xffffffff if s.keys and s.keys[0][0] <= s.frames() else 0
            elif fn == 2:
                k = s.keys.pop(0)[1]; s.D[0] = k << 16
            else: raise CPUException('BIOS %d' % fn)
        elif n == 14:
            if fn == 4: s.D[0] = 0
            elif fn in (2, 3): s.D[0] = s.phys
            elif fn == 5:
                p = s.rl(sp + 6)
                if p != 0xffffffff and p != 0: s.phys = p; s.vbase = p
            elif fn == 37:
                while True:
                    s.icount += 1
                    if s.icount >= s.next_vbl: s.next_vbl = s.icount + 20000; s.vbl_tick(); break
            elif fn == 64: s.D[0] = 2 if s.blt else 0
            else: raise CPUException('XBIOS %d' % fn)
        else: raise CPUException('trap #%d' % n)
    def linea(s, op):
        if op == 0xa000: s.A[0] = 0x1800; s.D[0] = 0x1800; s.A[1] = 0x1400; s.A[2] = 0x1600
        elif op in (0xa009, 0xa00a): pass
        else: raise CPUException('line-A $%04x' % op)
    def frames(s): return 0
    # ---------------------------------------------------------------- the screen
    def screen_rgb(s, base=None):
        base = s.vbase if base is None else base
        import numpy as np
        raw = np.frombuffer(bytes(s.mem[base:base + 32000]), dtype='>u2').reshape(200, 20, 4)
        pix = np.zeros((200, 320), np.uint8)
        for p in range(4):
            bits = np.unpackbits(raw[:, :, p].astype('>u2').view(np.uint8).reshape(200, 40), axis=1)
            pix |= (bits << p).astype(np.uint8)
        pal = np.zeros((16, 3), np.uint8)
        for i, w in enumerate(s.palette):
            for c, sh in enumerate((8, 4, 0)):
                n = (w >> sh) & 15; n = ((n & 7) << 1) | (n >> 3)
                pal[i, c] = n * 17
        return pix, pal[pix]
