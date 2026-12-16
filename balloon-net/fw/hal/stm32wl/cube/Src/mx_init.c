/* Peripheral set-up for the L1 board, in the shape STM32CubeMX generates from l1.ioc
 * (MX_*_Init + HAL_*_MspInit). Clock tree as ST's SubGHz_Phy examples: MSI 48 MHz with
 * MSI-PLL locked to the 32.768 kHz LSE, radio on the module's 32 MHz TCXO. */
#include "main.h"

#include "rtc.h"
#include "stm32_timer.h"
#include "subghz.h"

UART_HandleTypeDef huart1, huart2;
ADC_HandleTypeDef hadc;
IWDG_HandleTypeDef hiwdg;
RTC_HandleTypeDef hrtc;
SUBGHZ_HandleTypeDef hsubghz;

void Error_Handler(void) {
    __disable_irq();
    for (;;) {}   /* the IWDG resets us */
}

void SystemClock_Config(void) {
    RCC_OscInitTypeDef osc = {0};
    RCC_ClkInitTypeDef clk = {0};
    HAL_PWR_EnableBkUpAccess();
    __HAL_RCC_LSEDRIVE_CONFIG(RCC_LSEDRIVE_LOW);
    __HAL_PWR_VOLTAGESCALING_CONFIG(PWR_REGULATOR_VOLTAGE_SCALE1);
    osc.OscillatorType = RCC_OSCILLATORTYPE_LSE | RCC_OSCILLATORTYPE_MSI;
    osc.LSEState = RCC_LSE_ON;
    osc.MSIState = RCC_MSI_ON;
    osc.MSICalibrationValue = RCC_MSICALIBRATION_DEFAULT;
    osc.MSIClockRange = RCC_MSIRANGE_11;   /* 48 MHz */
    osc.PLL.PLLState = RCC_PLL_NONE;
    if (HAL_RCC_OscConfig(&osc) != HAL_OK) Error_Handler();
    HAL_RCCEx_EnableMSIPLLMode();
    clk.ClockType = RCC_CLOCKTYPE_HCLK3 | RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK | RCC_CLOCKTYPE_PCLK1 |
                    RCC_CLOCKTYPE_PCLK2;
    clk.SYSCLKSource = RCC_SYSCLKSOURCE_MSI;
    clk.AHBCLKDivider = RCC_SYSCLK_DIV1;
    clk.APB1CLKDivider = RCC_HCLK_DIV1;
    clk.APB2CLKDivider = RCC_HCLK_DIV1;
    clk.AHBCLK3Divider = RCC_SYSCLK_DIV1;
    if (HAL_RCC_ClockConfig(&clk, FLASH_LATENCY_2) != HAL_OK) Error_Handler();
}

void MX_GPIO_Init(void) {
    GPIO_InitTypeDef g = {0};
    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_GPIOB_CLK_ENABLE();
    __HAL_RCC_GPIOC_CLK_ENABLE();
    /* safe levels first: motors coasting, driver asleep, cutters off, modem off, GNSS on */
    HAL_GPIO_WritePin(GPIOB, M1_IN2_Pin | M2_IN1_Pin | M2_IN2_Pin | CUT1_Pin | CUT2_Pin | SAT_EN_Pin, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(GPIOC, M1_IN1_Pin | DRV_SLEEP_Pin, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(GNSS_EN_N_GPIO_Port, GNSS_EN_N_Pin, GPIO_PIN_RESET);
    g.Mode = GPIO_MODE_OUTPUT_PP;
    g.Pull = GPIO_NOPULL;
    g.Speed = GPIO_SPEED_FREQ_LOW;
    g.Pin = M1_IN2_Pin | M2_IN1_Pin | M2_IN2_Pin | SAT_EN_Pin;
    HAL_GPIO_Init(GPIOB, &g);
    g.Pin = M1_IN1_Pin | DRV_SLEEP_Pin;
    HAL_GPIO_Init(GPIOC, &g);
    g.Pin = GNSS_EN_N_Pin;
    HAL_GPIO_Init(GNSS_EN_N_GPIO_Port, &g);
    g.Pin = CUT1_Pin | CUT2_Pin;
    g.Pull = GPIO_PULLDOWN;   /* a reset or brown-out never leaves a cutter burning */
    HAL_GPIO_Init(GPIOB, &g);
    g.Pin = VALVE_HALL_Pin;
    g.Mode = GPIO_MODE_INPUT;
    g.Pull = GPIO_PULLUP;
    HAL_GPIO_Init(VALVE_HALL_GPIO_Port, &g);
    g.Pin = HALL_Pin;
    g.Mode = GPIO_MODE_IT_FALLING;
    g.Pull = GPIO_PULLUP;
    HAL_GPIO_Init(HALL_GPIO_Port, &g);
    HAL_NVIC_SetPriority(HALL_EXTI_IRQn, 2, 0);
    HAL_NVIC_EnableIRQ(HALL_EXTI_IRQn);
}

static void uart_init(UART_HandleTypeDef *h, USART_TypeDef *inst, uint32_t baud) {
    h->Instance = inst;
    h->Init.BaudRate = baud;
    h->Init.WordLength = UART_WORDLENGTH_8B;
    h->Init.StopBits = UART_STOPBITS_1;
    h->Init.Parity = UART_PARITY_NONE;
    h->Init.Mode = UART_MODE_TX_RX;
    h->Init.HwFlowCtl = UART_HWCONTROL_NONE;
    h->Init.OverSampling = UART_OVERSAMPLING_16;
    h->Init.OneBitSampling = UART_ONE_BIT_SAMPLE_DISABLE;
    h->Init.ClockPrescaler = UART_PRESCALER_DIV1;
    h->AdvancedInit.AdvFeatureInit = UART_ADVFEATURE_NO_INIT;
    if (HAL_UART_Init(h) != HAL_OK) Error_Handler();
}

void MX_USART1_UART_Init(void) { uart_init(&huart1, USART1, 19200); }   /* RockBLOCK via S1 */
void MX_USART2_UART_Init(void) { uart_init(&huart2, USART2, 9600); }    /* GNSS */

void HAL_UART_MspInit(UART_HandleTypeDef *h) {
    GPIO_InitTypeDef g = {0};
    g.Mode = GPIO_MODE_AF_PP;
    g.Pull = GPIO_PULLUP;
    g.Speed = GPIO_SPEED_FREQ_LOW;
    g.Alternate = GPIO_AF7_USART1;   /* USART1 and USART2 are both AF7 on these pins */
    if (h->Instance == USART1) {
        RCC_PeriphCLKInitTypeDef pc = {0};
        pc.PeriphClockSelection = RCC_PERIPHCLK_USART1;
        pc.Usart1ClockSelection = RCC_USART1CLKSOURCE_PCLK2;
        if (HAL_RCCEx_PeriphCLKConfig(&pc) != HAL_OK) Error_Handler();
        __HAL_RCC_USART1_CLK_ENABLE();
        __HAL_RCC_GPIOA_CLK_ENABLE();
        g.Pin = GPIO_PIN_9 | GPIO_PIN_10;
        HAL_GPIO_Init(GPIOA, &g);
        HAL_NVIC_SetPriority(USART1_IRQn, 1, 0);
        HAL_NVIC_EnableIRQ(USART1_IRQn);
    } else if (h->Instance == USART2) {
        RCC_PeriphCLKInitTypeDef pc = {0};
        pc.PeriphClockSelection = RCC_PERIPHCLK_USART2;
        pc.Usart2ClockSelection = RCC_USART2CLKSOURCE_PCLK1;
        if (HAL_RCCEx_PeriphCLKConfig(&pc) != HAL_OK) Error_Handler();
        __HAL_RCC_USART2_CLK_ENABLE();
        __HAL_RCC_GPIOA_CLK_ENABLE();
        g.Pin = GPIO_PIN_2 | GPIO_PIN_3;
        g.Alternate = GPIO_AF7_USART2;
        HAL_GPIO_Init(GPIOA, &g);
        HAL_NVIC_SetPriority(USART2_IRQn, 1, 0);
        HAL_NVIC_EnableIRQ(USART2_IRQn);
    }
}

void HAL_UART_MspDeInit(UART_HandleTypeDef *h) {
    if (h->Instance == USART1) {
        __HAL_RCC_USART1_CLK_DISABLE();
        HAL_GPIO_DeInit(GPIOA, GPIO_PIN_9 | GPIO_PIN_10);
        HAL_NVIC_DisableIRQ(USART1_IRQn);
    } else if (h->Instance == USART2) {
        __HAL_RCC_USART2_CLK_DISABLE();
        HAL_GPIO_DeInit(GPIOA, GPIO_PIN_2 | GPIO_PIN_3);
        HAL_NVIC_DisableIRQ(USART2_IRQn);
    }
}

void MX_ADC_Init(void) {
    hadc.Instance = ADC;
    hadc.Init.ClockPrescaler = ADC_CLOCK_SYNC_PCLK_DIV4;
    hadc.Init.Resolution = ADC_RESOLUTION_12B;
    hadc.Init.DataAlign = ADC_DATAALIGN_RIGHT;
    hadc.Init.ScanConvMode = ADC_SCAN_DISABLE;
    hadc.Init.EOCSelection = ADC_EOC_SINGLE_CONV;
    hadc.Init.LowPowerAutoWait = DISABLE;
    hadc.Init.LowPowerAutoPowerOff = DISABLE;
    hadc.Init.ContinuousConvMode = DISABLE;
    hadc.Init.NbrOfConversion = 1;
    hadc.Init.DiscontinuousConvMode = DISABLE;
    hadc.Init.ExternalTrigConv = ADC_SOFTWARE_START;
    hadc.Init.ExternalTrigConvEdge = ADC_EXTERNALTRIGCONVEDGE_NONE;
    hadc.Init.DMAContinuousRequests = DISABLE;
    hadc.Init.Overrun = ADC_OVR_DATA_OVERWRITTEN;
    hadc.Init.SamplingTimeCommon1 = ADC_SAMPLETIME_160CYCLES_5;   /* 1 Mohm dividers: sample slowly */
    hadc.Init.SamplingTimeCommon2 = ADC_SAMPLETIME_160CYCLES_5;
    hadc.Init.OversamplingMode = DISABLE;
    hadc.Init.TriggerFrequencyMode = ADC_TRIGGER_FREQ_HIGH;
    if (HAL_ADC_Init(&hadc) != HAL_OK) Error_Handler();
    if (HAL_ADCEx_Calibration_Start(&hadc) != HAL_OK) Error_Handler();
}

void HAL_ADC_MspInit(ADC_HandleTypeDef *h) {
    if (h->Instance != ADC) return;
    GPIO_InitTypeDef g = {0};
    __HAL_RCC_ADC_CLK_ENABLE();
    __HAL_RCC_GPIOB_CLK_ENABLE();
    g.Pin = VBAT_SENSE_Pin | VSOL_SENSE_Pin;
    g.Mode = GPIO_MODE_ANALOG;
    g.Pull = GPIO_NOPULL;
    HAL_GPIO_Init(GPIOB, &g);
}

void MX_IWDG_Init(void) {   /* LSI 32 kHz / 256 = 125 Hz, 1000 counts = 8 s */
    hiwdg.Instance = IWDG;
    hiwdg.Init.Prescaler = IWDG_PRESCALER_256;
    hiwdg.Init.Window = IWDG_WINDOW_DISABLE;
    hiwdg.Init.Reload = 1000;
    if (HAL_IWDG_Init(&hiwdg) != HAL_OK) Error_Handler();
}

void MX_RTC_Init(void) {   /* binary-mode RTC for the SubGHz_Phy timer server (ST's example settings) */
    RTC_AlarmTypeDef alarm = {0};
    hrtc.Instance = RTC;
    hrtc.Init.AsynchPrediv = RTC_PREDIV_A;
    hrtc.Init.OutPut = RTC_OUTPUT_DISABLE;
    hrtc.Init.OutPutRemap = RTC_OUTPUT_REMAP_NONE;
    hrtc.Init.OutPutPolarity = RTC_OUTPUT_POLARITY_HIGH;
    hrtc.Init.OutPutType = RTC_OUTPUT_TYPE_OPENDRAIN;
    hrtc.Init.OutPutPullUp = RTC_OUTPUT_PULLUP_NONE;
    hrtc.Init.BinMode = RTC_BINARY_ONLY;
    if (HAL_RTC_Init(&hrtc) != HAL_OK) Error_Handler();
    if (HAL_RTCEx_SetSSRU_IT(&hrtc) != HAL_OK) Error_Handler();
    alarm.BinaryAutoClr = RTC_ALARMSUBSECONDBIN_AUTOCLR_NO;
    alarm.AlarmTime.SubSeconds = 0x0;
    alarm.AlarmMask = RTC_ALARMMASK_NONE;
    alarm.AlarmSubSecondMask = RTC_ALARMSUBSECONDBINMASK_NONE;
    alarm.Alarm = RTC_ALARM_A;
    if (HAL_RTC_SetAlarm_IT(&hrtc, &alarm, 0) != HAL_OK) Error_Handler();
}

void HAL_RTC_MspInit(RTC_HandleTypeDef *h) {
    if (h->Instance != RTC) return;
    RCC_PeriphCLKInitTypeDef pc = {0};
    pc.PeriphClockSelection = RCC_PERIPHCLK_RTC;
    pc.RTCClockSelection = RCC_RTCCLKSOURCE_LSE;
    if (HAL_RCCEx_PeriphCLKConfig(&pc) != HAL_OK) Error_Handler();
    __HAL_RCC_RTC_ENABLE();
    __HAL_RCC_RTCAPB_CLK_ENABLE();
    HAL_NVIC_SetPriority(TAMP_STAMP_LSECSS_SSRU_IRQn, 0, 0);
    HAL_NVIC_EnableIRQ(TAMP_STAMP_LSECSS_SSRU_IRQn);
    HAL_NVIC_SetPriority(RTC_Alarm_IRQn, 0, 0);
    HAL_NVIC_EnableIRQ(RTC_Alarm_IRQn);
}

void MX_SUBGHZ_Init(void) {
    hsubghz.Init.BaudratePrescaler = SUBGHZSPI_BAUDRATEPRESCALER_4;
    if (HAL_SUBGHZ_Init(&hsubghz) != HAL_OK) Error_Handler();
}

void HAL_SUBGHZ_MspInit(SUBGHZ_HandleTypeDef *h) {
    (void)h;
    __HAL_RCC_SUBGHZSPI_CLK_ENABLE();
    HAL_NVIC_SetPriority(SUBGHZ_Radio_IRQn, 0, 0);
    HAL_NVIC_EnableIRQ(SUBGHZ_Radio_IRQn);
}

void MX_SubGHz_Phy_Init(void) {   /* the timer server the radio driver needs; Radio.Init is in board_stm32wl.c */
    MX_RTC_Init();
    UTIL_TIMER_Init();
}

void HAL_MspInit(void) {}   /* the WL's PWR block needs no clock enable */
