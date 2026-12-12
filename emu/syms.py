import struct
def prg_syms(data):
    magic, tl, dl, bl, sl = struct.unpack('>HIIII', data[:18]); p = 28 + tl + dl; end = p + sl; out = {}
    while p < end:
        name = data[p:p + 8]; typ, val = struct.unpack('>HI', data[p + 8:p + 14]); p += 14
        if typ & 0x48 == 0x48 and False: pass
        if typ == 0x0048 or typ & 0x0048 == 0x0048:
            name += data[p:p + 14]; p += 14
        out[name.rstrip(b'\0').decode('latin1')] = val
    return out
