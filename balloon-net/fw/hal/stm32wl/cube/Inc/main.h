/* L1 flight board (Wio-E5 = STM32WLE5JC). Written in the shape STM32CubeMX generates (see l1.ioc).
 * Pin names are the nets of hw/board_spec.py. */
#ifndef __MAIN_H
#define __MAIN_H

#include "stm32wlxx_hal.h"

void Error_Handler(void);
void SystemClock_Config(void);
void MX_GPIO_Init(void);
void MX_USART1_UART_Init(void);
void MX_USART2_UART_Init(void);
void MX_ADC_Init(void);
void MX_IWDG_Init(void);
void MX_RTC_Init(void);
void MX_SUBGHZ_Init(void);
void MX_SubGHz_Phy_Init(void);

extern UART_HandleTypeDef huart1, huart2;
extern ADC_HandleTypeDef hadc;
extern IWDG_HandleTypeDef hiwdg;

/* RTC: 1024 Hz sub-second ticks for the SubGHz_Phy timer server (as ST's examples) */
#define RTC_N_PREDIV_S 10
#define RTC_PREDIV_S ((1 << RTC_N_PREDIV_S) - 1)
#define RTC_PREDIV_A ((1 << (15 - RTC_N_PREDIV_S)) - 1)

/* Wio-E5 module pin in brackets */
#define M1_IN1_Pin GPIO_PIN_1          /* [12] doser motor */
#define M1_IN1_GPIO_Port GPIOC
#define M1_IN2_Pin GPIO_PIN_6          /* [10] */
#define M1_IN2_GPIO_Port GPIOB
#define M2_IN1_Pin GPIO_PIN_5          /* [11] valve motor */
#define M2_IN1_GPIO_Port GPIOB
#define M2_IN2_Pin GPIO_PIN_7          /* [9] */
#define M2_IN2_GPIO_Port GPIOB
#define DRV_SLEEP_Pin GPIO_PIN_0       /* [13] DRV8837 nSLEEP, high = awake */
#define DRV_SLEEP_GPIO_Port GPIOC
#define CUT1_Pin GPIO_PIN_10           /* [20] neck nichrome */
#define CUT1_GPIO_Port GPIOB
#define CUT2_Pin GPIO_PIN_14           /* [26] payload-line nichrome */
#define CUT2_GPIO_Port GPIOB
#define SAT_EN_Pin GPIO_PIN_15         /* [5] I2C_SCL net, S1 board enable */
#define SAT_EN_GPIO_Port GPIOB
#define VALVE_HALL_Pin GPIO_PIN_15     /* [6] I2C_SDA net, low = valve closed */
#define VALVE_HALL_GPIO_Port GPIOA
#define HALL_Pin GPIO_PIN_9            /* [25] doser pocket hall, EXTI9 */
#define HALL_GPIO_Port GPIOB
#define HALL_EXTI_IRQn EXTI9_5_IRQn
#define GNSS_EN_N_Pin GPIO_PIN_0       /* [23] = PA0 per the Wio-E5 / LoRa-E5 datasheet pin table */
#define GNSS_EN_N_GPIO_Port GPIOA
#define VBAT_SENSE_Pin GPIO_PIN_3      /* [8] ADC_IN2 */
#define VSOL_SENSE_Pin GPIO_PIN_4      /* [7] ADC_IN3 */
#define RF_CTRL1_Pin GPIO_PIN_4        /* inside the Wio-E5: RF switch */
#define RF_CTRL2_Pin GPIO_PIN_5
#define RF_CTRL_GPIO_Port GPIOA

#endif
