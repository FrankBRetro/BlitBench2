"""wrap a raw rmac -fr image (org $4000) in a DRI ABS (type 1, $601B: absolute) header: everything as text"""
import sys
raw = open(sys.argv[1], 'rb').read()
org = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0x4000
if len(raw) & 1: raw += b'\0'
h = (0x601B).to_bytes(2, 'big') + len(raw).to_bytes(4, 'big') + bytes(4) + bytes(4) + bytes(4) + bytes(4) \
    + org.to_bytes(4, 'big') + (org + len(raw)).to_bytes(4, 'big') + (org + len(raw)).to_bytes(4, 'big') + b'\xff\xff'
assert len(h) == 0x24
open(sys.argv[2], 'wb').write(h + raw)
