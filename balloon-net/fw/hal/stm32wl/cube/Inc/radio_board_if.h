/* Radio board interface for the Wio-E5: RF switch on PA4/PA5 (RX: PA4=1 PA5=0; TX RFO_HP: PA4=0 PA5=1;
 * RFO_LP not wired), as RIOT's lora-e5-dev board and the kewl.org Wio-E5 notes. TCXO powered from PB0
 * (VDD_TCXO) inside the module. Measure TX power into a dummy load at bring-up. */
#ifndef RADIO_BOARD_IF_H
#define RADIO_BOARD_IF_H
#include "platform.h"

#define RBI_CONF_RFO_LP_HP 0
#define RBI_CONF_RFO_LP 1
#define RBI_CONF_RFO_HP 2
#define RBI_CONF_RFO RBI_CONF_RFO_HP
#define IS_TCXO_SUPPORTED 1U
#define IS_DCDC_SUPPORTED 1U

typedef enum { RBI_SWITCH_OFF = 0, RBI_SWITCH_RX = 1, RBI_SWITCH_RFO_LP = 2, RBI_SWITCH_RFO_HP = 3 } RBI_Switch_TypeDef;
typedef enum { RBI_RFO_LP_MAXPOWER = 0, RBI_RFO_HP_MAXPOWER = 1 } RBI_RFOMaxPowerConfig_TypeDef;

int32_t RBI_Init(void);
int32_t RBI_DeInit(void);
int32_t RBI_ConfigRFSwitch(RBI_Switch_TypeDef Config);
int32_t RBI_GetTxConfig(void);
int32_t RBI_IsTCXO(void);
int32_t RBI_IsDCDC(void);
int32_t RBI_GetRFOMaxPowerConfig(RBI_RFOMaxPowerConfig_TypeDef Config);
#endif
