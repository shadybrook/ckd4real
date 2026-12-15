/* main() for the L1 board. Drop into a CubeMX-generated STM32WLE5JC project (replacing its
 * user-code sections) together with src/ and board_stm32wl.c; build with -DFW_PROFILE=PROFILE_TIER_H etc.
 * Not yet built: see board_stm32wl.c STATUS. */
#ifdef USE_HAL_DRIVER

#include "../../src/board.h"
#include "../../src/flight.h"
#include "main.h"

void board_radio_init(void);
static app_t app;   /* ~10 KB, most of it the sand estimator's 200 particles */

int main(void) {
    HAL_Init();
    SystemClock_Config();
    MX_GPIO_Init();
    MX_USART1_UART_Init();
    MX_USART2_UART_Init();
    MX_ADC_Init();
    MX_IWDG_Init();
    MX_SubGHz_Phy_Init();
    board_radio_init();
    static const profile_t profile = FW_PROFILE;
    app_init(&app, &profile);
    HAL_Delay(2000);   /* let the GNSS boot before sending it the airborne-mode command */
    app_preflight(&app);
    for (;;) {
        uint32_t t0 = HAL_GetTick();
        app_tick(&app);
        while (HAL_GetTick() - t0 < 100) __WFI();   /* TODO: STOP2 + LPTIM wake for the night budget */
    }
}

#endif
