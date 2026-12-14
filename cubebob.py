"""CUBEBOB (FXLAB/cubebob) in BlitBench 2: where its generators are, its module's source for the STE and the A500
(its labels cb_..., its entry cb_start, its counts cb_results), its names for the report.
(C) 2026 Francis C Bullen - MIT licence"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
for d in (os.path.join(HERE, 'FXLAB', 'cubebob'), os.path.join(HERE, '..', 'FXLAB', 'cubebob'), os.path.join(HERE, '..', '..', 'FXLAB', 'cubebob'),
          '/home/claude/fxlab/cubebob'):
    if os.path.exists(os.path.join(d, 'cb_module.py')): DIR = os.path.abspath(d); break
else: raise SystemExit('CUBEBOB not found (FXLAB/cubebob beside LINES)')
sys.path.insert(0, DIR)
BDIR = os.path.join(HERE, 'build_cb')                      # (its font: generated here; gitignored)

def data():
    import cb_data; return cb_data
def st_module():
    import cb_module; return cb_module.st_module(BDIR)
def ami_module(hk_any, hk_chip):
    import cb_module; return cb_module.ami_module(os.path.join(HERE, 'amiga', 'build_cb'), hk_any, hk_chip)
def files():
    """the .PK files (name: bytes): beside the program"""
    return data().files()

SMALL = {25: 'See-through cube', 27: 'Inside-out cube', 28: 'Three rails', 29: 'Torus'}
PASS = {'sp': 'Spans', 'lm': 'Masked', 'gh': 'Ghost (OR)', 'wb': 'Wobble', 'xo': 'XOR', 'rf': 'Reflection',
        'ir': 'Iris clip', 'sh': 'Shimmer', 'sn': 'Sheen (smudge / A500: channels)', 'rl': 'Relight (smudge / channels)'}
