"""CUBEBOB's screen files (CB25-29.PK: the small cubes; CUBE.PK, FRUSTUM.PK, TORUS.PK: the large shapes), rendered by
FXLAB's own hall of mirrors: here (the STE's drive) and in runami/ (the A500's).  python3 gen_files.py
(C) 2026 Francis C Bullen - MIT licence"""
import os, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import cb_data as C
F = C.files()
for d in (here, os.path.join(here, 'runami')):
    os.makedirs(d, exist_ok=True)
    for nm, b in F.items(): open(os.path.join(d, nm), 'wb').write(b)
print('files', ', '.join(F))
