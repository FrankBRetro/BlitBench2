"""HSJAG's build: hsjag.s from hsjag.py, assembled by rmac (an absolute image at $4000), then HSJAG.ABS (DRI
absolute, $601B) and HSJAG.J64 (a 1 MB cartridge whose loader copies the image to $4000). (C) 2026 Francis C Bullen
- MIT licence"""
import os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
rmac = os.environ.get('RMAC', 'rmac')
py = sys.executable
subprocess.check_call([py, os.path.join(here, 'hsjag.py')], cwd=here)
subprocess.check_call([rmac, '-fr', '-i' + here, '-o', 'hsjag.bin', 'hsjag.s'], cwd=here)
subprocess.check_call([py, 'mkabs.py', 'hsjag.bin', 'HSJAG.ABS'], cwd=here)
subprocess.check_call([py, 'mkrom.py', 'hsjag.bin', 'HSJAG.J64'], cwd=here, env=dict(os.environ, RMAC=rmac))
print('HSJAG.ABS, HSJAG.J64 built')
