"""CUBEBOB.PRG (the STE): python3 build_st.py (rmac: RMAC=/path/to/rmac). (C) 2026 Francis C Bullen - MIT licence"""
import os, sys, subprocess, shutil
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import cb_st
RMAC = os.environ.get('RMAC') or shutil.which('rmac') or '/tmp/rmacb/rmac/rmac'
bdir = os.path.join(here, 'build')
src = cb_st.source(bdir)
open(os.path.join(bdir, 'cbste.s'), 'w').write(src)
r = subprocess.run([RMAC, '-px', '-o', os.path.join(here, 'CUBEBOB.PRG'), os.path.join(bdir, 'cbste.s')], capture_output=True, text=True)
if r.returncode or 'rror' in r.stdout + r.stderr: print(r.stdout[-3000:], r.stderr[-3000:]); sys.exit(1)
print('CUBEBOB.PRG', os.path.getsize(os.path.join(here, 'CUBEBOB.PRG')))
import cb_data as C
for nm, b in C.files().items(): open(os.path.join(here, nm), 'wb').write(b)
print('files', ', '.join(C.files()))
