/* Wio-E5 radio board interface: RF switch PA4/PA5 (RX: 1/0, TX high power: 0/1), HP PA, TCXO, SMPS. */
#include "radio_board_if.h"

int32_t RBI_Init(void) {
    GPIO_InitTypeDef g = {0};
    __HAL_RCC_GPIOA_CLK_ENABLE();
    g.Pin = RF_CTRL1_Pin | RF_CTRL2_Pin;
    g.Mode = GPIO_MODE_OUTPUT_PP;
    g.Pull = GPIO_NOPULL;
    g.Speed = GPIO_SPEED_FREQ_HIGH;
    HAL_GPIO_Init(RF_CTRL_GPIO_Port, &g);
    HAL_GPIO_WritePin(RF_CTRL_GPIO_Port, RF_CTRL1_Pin | RF_CTRL2_Pin, GPIO_PIN_RESET);
    return 0;
}

int32_t RBI_DeInit(void) {
    HAL_GPIO_WritePin(RF_CTRL_GPIO_Port, RF_CTRL1_Pin | RF_CTRL2_Pin, GPIO_PIN_RESET);
    return 0;
}

int32_t RBI_ConfigRFSwitch(RBI_Switch_TypeDef c) {
    GPIO_PinState s1 = GPIO_PIN_RESET, s2 = GPIO_PIN_RESET;
    if (c == RBI_SWITCH_RX) s1 = GPIO_PIN_SET;
    else if (c == RBI_SWITCH_RFO_HP || c == RBI_SWITCH_RFO_LP) s2 = GPIO_PIN_SET;   /* only HP is wired */
    HAL_GPIO_WritePin(RF_CTRL_GPIO_Port, RF_CTRL1_Pin, s1);
    HAL_GPIO_WritePin(RF_CTRL_GPIO_Port, RF_CTRL2_Pin, s2);
    return 0;
}

int32_t RBI_GetTxConfig(void) { return RBI_CONF_RFO; }
int32_t RBI_IsTCXO(void) { return IS_TCXO_SUPPORTED; }
int32_t RBI_IsDCDC(void) { return IS_DCDC_SUPPORTED; }
int32_t RBI_GetRFOMaxPowerConfig(RBI_RFOMaxPowerConfig_TypeDef c) { return c == RBI_RFO_LP_MAXPOWER ? 15 : 22; }
