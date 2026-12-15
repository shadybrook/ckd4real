/* main() for the L1 board. Peripheral set-up is in cube/Src/mx_init.c (CubeMX layout, cube/l1.ioc).
 * Build: make -C fw stm32 [PROFILE=PROFILE_TIER_S]. Built, not yet run on hardware. */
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
    if (board_id() == 0xFFFF || board_id() == 0) app.st = ST_NOGO;   /* not provisioned: tools/provision.py */
    for (;;) {
        uint32_t t0 = HAL_GetTick();
        app_tick(&app);
        while (HAL_GetTick() - t0 < 100) __WFI();   /* TODO: STOP2 + LPTIM wake for the night budget */
    }
}

#endif
