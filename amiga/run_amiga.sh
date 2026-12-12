#!/bin/sh
# AMILINES in FS-UAE: an A500 (68000, OCS, Kickstart 1.3), cycle-exact, booting from the run/ folder (a directory
# drive: s/startup-sequence runs AMILINES). Run twice: 512K chip + 512K slow (the code in the slow RAM, on the chip
# bus: AMILINES_CHIP.TXT), then with 2 MB of Zorro II fast RAM as well (the code and frames there, off the chip bus:
# AMILINES_FAST.TXT). compare.py then writes AMIGA_VS_STE.PDF from those and ../LINES.PDF (the STE's: ../run.sh report).
#   ./run_amiga.sh          build, run both at once (two FS-UAE windows), compare
#   ./run_amiga.sh serial   the two runs one after the other
#   ./run_amiga.sh chip | fast   build, run the one, compare with what there is
#   ./run_amiga.sh build    build only: run/ (AMILINES, s/startup-sequence, RunAmiLines) and AMILINES.ADF
#   ./run_amiga.sh adf      the disk image for a real A500 (AMILINES.ADF): boots into AMILINES, which writes
#                           AMILINES.TXT onto the disk (leave it write-enabled); then: ./run_amiga.sh compare FILE
#   ./run_amiga.sh compare [CHIP.TXT [FAST.TXT]]   the comparison only (e.g. figures from a real Amiga)
# Environment: FSUAE=/path/to/fs-uae  KICK=/path/to/kick13.rom (default: kick/kick13.rom here; your own copy, never
# shipped)  WB=/path/to/workbench13.adf (default: kick/wb13.adf; your own disk, never shipped: its c, l, libs and devs
# are copied into run/ so the shell after the benchmark has commands)  RMAC=/path/to/rmac (only to build)
set -e
cd "$(dirname "$0")"
KICK=${KICK:-$PWD/kick/kick13.rom}
WB=${WB:-$PWD/kick/wb13.adf}
build() {
  python3 build.py
  python3 adf.py AMILINES.ADF AMILINES AMILINES=run/AMILINES FASTFIRST=run/FASTFIRST s/startup-sequence=run/s/startup-sequence RunAmiLines=run/RunAmiLines
}
findfs() {
  [ -n "$FSUAE" ] && return
  for f in "$(command -v fs-uae 2>/dev/null)" /Applications/FS-UAE.app/Contents/MacOS/fs-uae \
           "$HOME/Applications/FS-UAE.app/Contents/MacOS/fs-uae" \
           "/Applications/FS-UAE Launcher.app/Contents/FS-UAE.app/Contents/MacOS/fs-uae"; do
    [ -n "$f" ] && [ -x "$f" ] && { FSUAE="$f"; return; }
  done
  echo "FS-UAE not found: FSUAE=/path/to/fs-uae ./run_amiga.sh"; exit 1
}
case "${1:-}" in
  build|adf) build; exit 0 ;;
  compare) shift; python3 compare.py ../LINES.PDF "${1:-run/AMILINES_CHIP.TXT}" "${2:-run/AMILINES_FAST.TXT}" AMIGA_VS_STE.PDF; exit 0 ;;
esac
[ -f "$KICK" ] || { echo "Kickstart 1.3 not found at $KICK (KICK=/path/to/kick13.rom)"; exit 1; }
findfs
[ -f run/AMILINES ] || build
# FS-UAE takes a host file's Amiga protection bits from its .uaem file, else from the host's: without the e bit
# AmigaDOS won't run it ("file is not executable") and the boot stops at a bare CLI
chmod 755 run/AMILINES run/FASTFIRST; chmod 644 run/s/startup-sequence run/RunAmiLines
D=$(date '+%Y-%m-%d %H:%M:%S.00')
printf -- '----rwed %s\n' "$D" > run/AMILINES.uaem
printf -- '----rwed %s\n' "$D" > run/FASTFIRST.uaem
printf -- '----rwed %s\n' "$D" > run/s/startup-sequence.uaem
printf -- '--s-rwed %s\n' "$D" > run/RunAmiLines.uaem
if [ -f "$WB" ]; then
  [ -d run/c ] || python3 adf_extract.py "$WB" run c l libs devs
  printf 'C:SetPatch >NIL:\nFASTFIRST\nAMILINES\n' > run/s/startup-sequence
else
  printf 'FASTFIRST\nAMILINES\n' > run/s/startup-sequence
fi
runone() {   # chip | fast: its own copy of run/ (run_chip/, run_fast/), its own FS-UAE - so both can run at once
  B=run_$1; mkdir -p "$B"; cp -R run/. "$B"/; rm -f "$B"/AMILINES.TXT "$B"/AMILINES_*.TXT
  V=$("$FSUAE" --version 2>/dev/null | head -1 || true)
  if [ "$1" = fast ]; then FAST=2048; MEMT="512K chip + 512K slow + 2M fast"; else FAST=0; MEMT="512K chip + 512K slow"; fi
  printf 'FS-UAE %s, A500 cycle-exact, 68000, OCS, %s, Kickstart 1.3\n' "${V:-}" "$MEMT" > "$B"/EMULATOR.TXT
  {
    echo '[fs-uae]'
    echo 'amiga_model = A500'
    echo "kickstart_file = $KICK"
    echo 'chip_memory = 512'
    echo 'slow_memory = 512'
    echo "fast_memory = $FAST"
    echo 'accuracy = 1'
    echo 'uae_cpu_cycle_exact = true'
    echo 'uae_blitter_cycle_exact = true'
    echo 'uae_cycle_exact = true'
    echo "hard_drive_0 = $PWD/$B"
    echo 'hard_drive_0_label = AMILINES'
    echo 'floppy_drive_0 ='
    echo 'automatic_input_grab = 0'
    echo "warp_mode = ${WARP:-1}"                    # (WARP=0: normal speed; the timing is the emulated machine's either way)
  } > "$B"/amilines.fs-uae
  echo "FS-UAE, $1 RAM ($MEMT): AMILINES runs about 35 emulated minutes, in warp mode (the figures are the emulated A500's), then FS-UAE is closed."
  "$FSUAE" "$B"/amilines.fs-uae > "$B"/fs-uae.log 2>&1 &
  P=$!
  n=0
  while [ ! -s "$B"/AMILINES.TXT ] || ! grep -q '^END' "$B"/AMILINES.TXT 2>/dev/null; do
    sleep 2; n=$((n + 2))
    kill -0 $P 2>/dev/null || { echo "$1: FS-UAE ended without AMILINES.TXT (see $B/fs-uae.log)"; return 1; }
    [ $n -gt 7200 ] && { echo "$1: no AMILINES.TXT after 2 hours (see $B/fs-uae.log)"; kill $P; return 1; }
  done
  sleep 3; kill $P 2>/dev/null || true
  OUT=run/AMILINES_CHIP.TXT; [ "$1" = fast ] && OUT=run/AMILINES_FAST.TXT
  mv "$B"/AMILINES.TXT "$OUT"
  echo "$1: $(grep '^CODE' "$OUT" || true) -> $OUT"
}
case "${1:-}" in
  chip) runone chip ;;
  fast) runone fast ;;
  serial) runone chip; runone fast ;;
  *) runone chip & C=$!; sleep 5; runone fast & F=$!     # both at once, each in its own FS-UAE window
     R=0; wait $C || R=1; wait $F || R=1
     [ $R = 0 ] || echo "a run failed: the comparison uses whatever figures there are" ;;
esac
python3 compare.py ../LINES.PDF run/AMILINES_CHIP.TXT run/AMILINES_FAST.TXT AMIGA_VS_STE.PDF
