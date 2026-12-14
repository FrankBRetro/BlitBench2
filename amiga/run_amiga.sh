#!/bin/sh
# BlitBench 2 in FS-UAE: an A500 (68000, OCS with the ECS Agnus, Kickstart 1.3), cycle-exact, booting from the run/ folder (a directory
# drive: s/startup-sequence runs BlitBench 2). Run twice: 1M chip (ECS Agnus: CUBEBOB's screens need it) + 512K slow (the
# code in the slow RAM, on the chip bus: BLTBNCH2_CHIP.TXT), then with 2 MB of Zorro II fast RAM as well (the code and frames there, off the chip bus:
# BLTBNCH2_FAST.TXT). compare.py then writes AMIGA_VS_STE.PDF from those and ../BLTBNCH2.PDF (the STE's: ../run.sh report).
#   ./run_amiga.sh          build, run both at once (two FS-UAE windows), compare
#   ./run_amiga.sh serial   the two runs one after the other
#   ./run_amiga.sh chip | fast   build, run the one, compare with what there is
#   ./run_amiga.sh view     FXLAB's effects only (FXONLY=1), chip RAM, at normal speed (no warp): to watch them
#   ./run_amiga.sh build    build only: run/ (BlitBench 2, s/startup-sequence, RunBlitBench) and BLTBNCH2.ADF
#   ./run_amiga.sh adf      the disk image for a real A500 (BLTBNCH2.ADF): boots into BlitBench 2, which writes
#                           BLTBNCH2.TXT onto the disk (leave it write-enabled); then: ./run_amiga.sh compare FILE
#   ./run_amiga.sh compare [CHIP.TXT [FAST.TXT]]   the comparison only (e.g. figures from a real Amiga)
# Environment: FSUAE=/path/to/fs-uae  KICK=/path/to/kick13.rom (default: kick/kick13.rom here; your own copy, never
# shipped)  WB=/path/to/workbench13.adf (default: kick/wb13.adf; your own disk, never shipped: its c, l, libs and devs
# are copied into run/ so the shell after the benchmark has commands)  RMAC=/path/to/rmac (only to build)
set -e
cd "$(dirname "$0")"
KICK=${KICK:-$PWD/kick/kick13.rom}
WB=${WB:-$PWD/kick/wb13.adf}
build() {   # (FXONLY=1: only FXLAB's effects measured)
  if [ -z "$RMAC" ] && ! command -v rmac >/dev/null 2>&1 && [ ! -x /tmp/rmacb/rmac/rmac ]; then
    if [ -f run/BLTBNCHF ] && { [ -n "$FXONLY" ] || [ -f run/BLTBNCH2 ]; }; then
      echo "rmac not found (RMAC=/path/to/rmac to rebuild): using the programs already built in run/"; return 0
    fi
    echo "rmac not found: RMAC=/path/to/rmac ./run_amiga.sh"; exit 1
  fi
  python3 build.py
  if [ -f run/BLTBNCH2 ] && [ -z "$FXONLY" ]; then
    python3 adf.py BLTBNCH2.ADF BLITBENCH2 BLTBNCH2=run/BLTBNCH2 BLTBNCHF=run/BLTBNCHF FASTFIRST=run/FASTFIRST s/startup-sequence=run/s/startup-sequence RunBlitBench=run/RunBlitBench
  fi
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
  view) FXONLY=1 build; touch run/.fxonly; export WARP=0 VIEW=1 ;;   # (FXLAB's effects only, at the A500's own speed)
  build|adf) build; exit 0 ;;
  compare) shift; if [ $# -gt 0 ]; then python3 compare.py ../BLTBNCH2.PDF "$@" AMIGA_VS_STE.PDF; else python3 compare.py ../BLTBNCH2.PDF run/BLTBNCH2_CHIP.TXT run/BLTBNCH2_FAST.TXT run/BLTBNCHF_CHIP.TXT run/BLTBNCHF_FAST.TXT run/BLTBNCHC_CHIP.TXT run/BLTBNCHC_FAST.TXT AMIGA_VS_STE.PDF; fi; exit 0 ;;
esac
[ -f "$KICK" ] || { echo "Kickstart 1.3 not found at $KICK (KICK=/path/to/kick13.rom)"; exit 1; }
findfs
if [ -z "$VIEW" ]; then           # (a full run after a view: both programs built again)
  if [ ! -f run/BLTBNCHC ] || [ ! -f run/BLTBNCH2 ] || [ ! -f run/BLTBNCHF ] || [ -f run/.fxonly ]; then rm -f run/.fxonly; build; fi
  PROGS="BLTBNCHC BLTBNCH2 BLTBNCHF"           # (CUBEBOB first, on its own: the chip run can't hold it with BLTBNCH2)
else
  PROGS="BLTBNCHF"
fi
# FS-UAE takes a host file's Amiga protection bits from its .uaem file, else from the host's: without the e bit
# AmigaDOS won't run it ("file is not executable") and the boot stops at a bare CLI
for p in $PROGS; do chmod 755 run/$p; done
chmod 755 run/FASTFIRST; chmod 644 run/s/startup-sequence run/RunBlitBench
D=$(date '+%Y-%m-%d %H:%M:%S.00')
for p in $PROGS; do printf -- '----rwed %s\n' "$D" > run/$p.uaem; done
printf -- '----rwed %s\n' "$D" > run/FASTFIRST.uaem
printf -- '----rwed %s\n' "$D" > run/s/startup-sequence.uaem
printf -- '--s-rwed %s\n' "$D" > run/RunBlitBench.uaem
if [ -f "$WB" ]; then
  [ -d run/c ] || python3 adf_extract.py "$WB" run c l libs devs
  printf 'C:SetPatch >NIL:\nFASTFIRST\n%s\n' $PROGS > run/s/startup-sequence
else
  printf 'FASTFIRST\n%s\n' $PROGS > run/s/startup-sequence
fi
runone() {   # chip | fast: its own copy of run/ (run_chip/, run_fast/), its own FS-UAE - so both can run at once
  B=run_$1; mkdir -p "$B"; cp -R run/. "$B"/; rm -f "$B"/BLTBNCHC.TXT "$B"/BLTBNCHC_*.TXT "$B"/BLTBNCH2.TXT "$B"/BLTBNCH2_*.TXT "$B"/BLTBNCHF.TXT "$B"/BLTBNCHF_*.TXT
  LAST=BLTBNCHF.TXT                                # (the effects' program runs last: its END ends the run)
  V=$("$FSUAE" --version 2>/dev/null | head -1 || true)
  if [ "$1" = fast ]; then FAST=2048; MEMT="1M chip (ECS Agnus) + 512K slow + 2M fast"; else FAST=0; MEMT="1M chip (ECS Agnus) + 512K slow"; fi
  printf 'FS-UAE %s, A500 cycle-exact, 68000, OCS, %s, Kickstart 1.3\n' "${V:-}" "$MEMT" > "$B"/EMULATOR.TXT
  {
    echo '[fs-uae]'
    echo 'amiga_model = A500'
    echo "title = BlitBench 2 - $(echo $1 | tr a-z A-Z): $MEMT"   # (the window's title: which run this is)
    echo "sub_title = $(echo $1 | tr a-z A-Z) RAM run"
    echo "kickstart_file = $KICK"
    echo 'chipset = ecs_agnus'                    # (the 8372A: 1 MB of chip - CUBEBOB's screens need it)
    echo 'chip_memory = 1024'
    echo 'slow_memory = 512'
    echo "fast_memory = $FAST"
    echo 'accuracy = 1'
    echo 'uae_cpu_cycle_exact = true'
    echo 'uae_blitter_cycle_exact = true'
    echo 'uae_cycle_exact = true'
    echo "hard_drive_0 = $PWD/$B"
    echo 'hard_drive_0_label = BLTBNCH2'
    echo 'floppy_drive_0 ='
    echo 'automatic_input_grab = 0'
    echo "warp_mode = ${WARP:-1}"                    # (WARP=0: normal speed; the timing is the emulated machine's either way)
  } > "$B"/amilines.fs-uae
  if [ -n "$VIEW" ]; then echo "FS-UAE, $1 RAM ($MEMT): the effects alone, about 15 minutes at normal speed, then FS-UAE is closed."; else echo "FS-UAE, $1 RAM ($MEMT): BlitBench 2 runs about 45 emulated minutes (CUBEBOB first), in warp mode (the figures are the emulated A500's), then FS-UAE is closed."; fi
  "$FSUAE" "$B"/amilines.fs-uae > "$B"/fs-uae.log 2>&1 &
  P=$!
  n=0
  while [ ! -s "$B"/$LAST ] || ! grep -q '^END' "$B"/$LAST 2>/dev/null; do
    sleep 2; n=$((n + 2))
    kill -0 $P 2>/dev/null || { echo "$1: FS-UAE ended without $LAST (see $B/fs-uae.log)"; return 1; }
    [ $n -gt 10800 ] && { echo "$1: no $LAST after 3 hours (see $B/fs-uae.log)"; kill $P; return 1; }
  done
  sleep 3; kill $P 2>/dev/null || true
  SFX=CHIP; [ "$1" = fast ] && SFX=FAST; [ -n "$VIEW" ] && SFX=VIEW
  for t in BLTBNCHC BLTBNCH2 BLTBNCHF; do
    [ -f "$B"/$t.TXT ] || continue
    mv "$B"/$t.TXT run/${t}_$SFX.TXT
    echo "$1: $(grep '^CODE' run/${t}_$SFX.TXT || true) -> run/${t}_$SFX.TXT"
  done
}
case "${1:-}" in
  view) runone chip; exit 0 ;;
  chip) runone chip ;;
  fast) runone fast ;;
  serial) runone chip; runone fast ;;
  *) runone chip & C=$!; sleep 5; runone fast & F=$!     # both at once, each in its own FS-UAE window
     R=0; wait $C || R=1; wait $F || R=1
     [ $R = 0 ] || echo "a run failed: the comparison uses whatever figures there are" ;;
esac
python3 compare.py ../BLTBNCH2.PDF run/BLTBNCH2_CHIP.TXT run/BLTBNCH2_FAST.TXT run/BLTBNCHF_CHIP.TXT run/BLTBNCHF_FAST.TXT run/BLTBNCHC_CHIP.TXT run/BLTBNCHC_FAST.TXT AMIGA_VS_STE.PDF
