#!/bin/sh
# Build vjhead, a headless runner on Virtual Jaguar 2.1.3's core (no GUI, no SDL, no audio): it loads an ABS or a
# cartridge, runs N frames (PAL; NTSC=1 for NTSC) and dumps a RAM range and the screen (PPM).
#   VJSRC=~/vibe/jaguar/src/virtualjaguar ./build_vjhead.sh
#   ./vjhead HSJAG.ABS 100000 0x1ff0 0x110 res.bin shot.ppm     (EVERY=250 STOPDONE=1: dump every 250 frames, stop when done)
# vjhead.cpp and dacstub.cpp: (C) 2026 Francis C Bullen - MIT licence; Virtual Jaguar itself is GPL v3.
set -e
cd "$(dirname "$0")"
VJSRC=${VJSRC:-$HOME/vibe/jaguar/src/virtualjaguar}
O=obj; mkdir -p $O
( cd "$VJSRC/src/m68000" && mkdir -p obj && make CROSS= INCS='-I. -I./obj' )
for f in blitter cdintf cdrom crc32 dsp eeprom event file filedb gpu jagbios jagbios2 jagcdbios jagdevcdbios \
         jagstub1bios jagstub2bios jagdasm jaguar jerry joystick log memory memtrack mmu op settings state tom \
         universalhdr unzip wavetable; do
  g++ -O2 -w -D__GCCUNIX__ -I"$VJSRC/src" -Ifakesdl -c "$VJSRC/src/$f.cpp" -o $O/$f.o
done
g++ -O2 -w -D__GCCUNIX__ -I"$VJSRC/src" -Ifakesdl -c dacstub.cpp -o $O/dacstub.o
g++ -O2 -w -D__GCCUNIX__ -I"$VJSRC/src" -Ifakesdl vjhead.cpp $O/*.o "$VJSRC/src/m68000/obj/libm68k.a" -lz -o vjhead
echo "vjhead built"
