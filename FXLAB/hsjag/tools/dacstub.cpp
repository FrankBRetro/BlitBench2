// headless: no audio (replaces Virtual Jaguar's dac.cpp). (C) 2026 Francis C Bullen - MIT licence

#include "dac.h"
void DACInit(void){} void DACReset(void){} void DACPauseAudioThread(bool){} void DACDone(void){}
void DACWriteByte(uint32_t, uint8_t, uint32_t){} void DACWriteWord(uint32_t, uint16_t, uint32_t){}
uint8_t DACReadByte(uint32_t, uint32_t){return 0;} uint16_t DACReadWord(uint32_t, uint32_t){return 0;}
