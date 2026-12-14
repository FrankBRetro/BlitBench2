#!/bin/sh
# regenerate, assemble BLTBNCH2.PRG, BLTBNCHT.PRG and the emulator's LINESTE.PRG (20 frames a test step)
set -e
cd "$(dirname "$0")/.."
R=${RMAC:-/tmp/rmacb/rmac/rmac}
python3 gen.py
$R -p -o BLTBNCH2.PRG lines.s
$R -px -o BLTBNCHT.PRG -l*linest.lst linest.s
sed 's/^STEPF\t\tequ\t100/STEPF\t\tequ\t20/' linest.s > emu/linest_emu.s
$R -px -o emu/LINESTE.PRG -l*emu/linest_emu.lst emu/linest_emu.s
