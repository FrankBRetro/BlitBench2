#!/bin/sh
# HSJAG - FXLAB's halftone sprite tests on the Atari Jaguar, to compare with the STE's (FXHS1.TXT, FXHS2.TXT) and the
# A500's (HSAMI.TXT). (C) 2026 Francis C Bullen - MIT licence
#   ./run.sh          Virtual Jaguar (vj, or virtualjaguar): HSJAG.ABS - the tests run by themselves, the results page
#                     at the end (also at $2000 in RAM: 5 words a test)
#   ./run.sh build    build HSJAG.ABS and HSJAG.J64 (python3 + numpy, rmac: RMAC=/path/to/rmac, or the Jaguar SDK's)
#   ./run.sh model    the theory: what a real Jaguar should manage (python3 model.py)
# BigPEmu: open HSJAG.J64 (the cartridge) or HSJAG.ABS from its menu.
# Neither emulator times the blitter or the bus: Virtual Jaguar's blits take no time at all, BigPEmu's aren't cycle
# exact - see README.md.
set -e
cd "$(dirname "$0")"
build() {
  RMAC=${RMAC:-$(command -v rmac 2>/dev/null || true)}
  [ -z "$RMAC" ] && [ -x "$HOME/vibe/jaguar/jaguar-sdk/tools/bin/rmac" ] && RMAC=$HOME/vibe/jaguar/jaguar-sdk/tools/bin/rmac
  if [ -z "$RMAC" ]; then
    [ -f HSJAG.ABS ] && { echo "rmac not found (RMAC=/path/to/rmac to rebuild): the program already built"; return 0; }
    echo "rmac not found: RMAC=/path/to/rmac ./run.sh build"; exit 1
  fi
  export RMAC
  python3 build.py
}
case "${1:-}" in
  build) build; exit 0 ;;
  model) exec python3 model.py ;;
esac
[ -f HSJAG.ABS ] || build
VJ=${VJ:-$(command -v vj 2>/dev/null || command -v virtualjaguar 2>/dev/null || true)}
[ -z "$VJ" ] && [ -x "$HOME/vibe/jaguar/bin/vj" ] && VJ=$HOME/vibe/jaguar/bin/vj
[ -z "$VJ" ] && { echo "Virtual Jaguar not found: VJ=/path/to/vj ./run.sh"; exit 1; }
exec "$VJ" "$PWD/HSJAG.ABS"
