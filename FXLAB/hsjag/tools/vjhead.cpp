// Headless Virtual Jaguar 2.1.3 runner (no GUI, no audio): load an ABS, run N frames (PAL by default),
// dump a RAM range and the screen. For automated checks only - VJ's blitter has no timing.
//   vjhead file.abs frames [dumpaddr dumplen dump.bin] [screen.ppm]
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "jaguar.h"
#include "settings.h"
#include "file.h"
#include "memory.h"
#include "tom.h"
#include "log.h"
#include "jagbios.h"
#include "jagbios2.h"
#include "m68000/m68kinterface.h"
extern uint32_t jaguarRunAddress;
static uint32_t scr[1024 * 640];
int main(int argc, char ** argv)
{
	if (argc < 3) { fprintf(stderr, "vjhead file.abs frames [addr len out.bin] [screen.ppm]\n"); return 1; }
	LogInit(getenv("VJLOG") ? getenv("VJLOG") : "/dev/null");
	memset(&vjs, 0, sizeof(vjs));
	vjs.hardwareTypeNTSC = getenv("NTSC") != NULL;
	vjs.GPUEnabled = true; vjs.DSPEnabled = true; vjs.useJaguarBIOS = false;
	vjs.biosType = BT_M_SERIES; vjs.useFastBlitter = getenv("FASTBLT") != NULL;
	JaguarInit();
	JaguarSetScreenPitch(1024); JaguarSetScreenBuffer(scr);
	memcpy(jagMemSpace + 0xE00000, jaguarBootROM, 0x20000);
	JaguarReset();
	if (!JaguarLoadFile(argv[1])) { fprintf(stderr, "load failed\n"); return 1; }
	SET32(jaguarMainRAM, 0, 0x00200000);
	SET32(jaguarMainRAM, 4, jaguarRunAddress);
	m68k_pulse_reset();
	int n = atoi(argv[2]);
	extern int op_start_log;
	int every = getenv("EVERY") ? atoi(getenv("EVERY")) : 0;
	for (int f = 0; f < n; f++) {
		if (getenv("OPLOG") && f == n - 1) op_start_log = 1;
		JaguarExecuteNew();
		if (every && argc >= 6 && (f + 1) % every == 0) {	// a progress dump: the RAM range, overwritten
			uint32_t ad = strtoul(argv[3], 0, 0), ln = strtoul(argv[4], 0, 0);
			FILE * o = fopen(argv[5], "wb"); fwrite(jagMemSpace + ad, 1, ln, o); fclose(o);
			uint16_t st = (jagMemSpace[0x1ff0] << 8) | jagMemSpace[0x1ff1];
			if (getenv("STOPDONE") && st == 0xD0E0) { n = f + 1; break; }
		}
	}
	int a = 3;
	if (argc >= 6) {
		uint32_t ad = strtoul(argv[3], 0, 0), ln = strtoul(argv[4], 0, 0);
		FILE * o = fopen(argv[5], "wb"); fwrite(jagMemSpace + ad, 1, ln, o); fclose(o); a = 6;
	}
	if (argc > a) {
		int w = TOMGetVideoModeWidth(), h = TOMGetVideoModeHeight();
		FILE * o = fopen(argv[a], "wb"); fprintf(o, "P6 %d %d 255\n", w, h);
		for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
			uint32_t p = scr[y * 1024 + x];          // RGBA, R in the top byte
			fputc(p >> 24, o); fputc(p >> 16, o); fputc(p >> 8, o);
		}
		fclose(o);
	}
	extern uint32_t OPGetListPointer(void); extern uint8_t tomRam8[];
	if (getenv("CLUT")) for (int i = 0; i < 256; i++) printf("%02X:%02X%02X%s", i, tomRam8[0x400 + 2 * i], tomRam8[0x401 + 2 * i], (i & 15) == 15 ? "\n" : " ");
	printf("pc=%06X frames=%d olp=%06X vmode=%04X\n", m68k_get_reg(NULL, M68K_REG_PC), n, OPGetListPointer(), (tomRam8[0x28] << 8) | tomRam8[0x29]);
	return 0;
}
