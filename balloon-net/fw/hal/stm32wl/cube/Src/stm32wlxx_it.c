#include "main.h"
#include "stm32wlxx_it.h"
#include "rtc.h"
#include "subghz.h"

void NMI_Handler(void) { for (;;) {} }
void HardFault_Handler(void) { for (;;) {} }   /* IWDG resets the board */
void MemManage_Handler(void) { for (;;) {} }
void BusFault_Handler(void) { for (;;) {} }
void UsageFault_Handler(void) { for (;;) {} }
void SVC_Handler(void) {}
void DebugMon_Handler(void) {}
void PendSV_Handler(void) {}
void SysTick_Handler(void) { HAL_IncTick(); }
void TAMP_STAMP_LSECSS_SSRU_IRQHandler(void) { HAL_RTCEx_SSRUIRQHandler(&hrtc); }
void EXTI9_5_IRQHandler(void) { HAL_GPIO_EXTI_IRQHandler(HALL_Pin); }
void USART1_IRQHandler(void) { HAL_UART_IRQHandler(&huart1); }
void USART2_IRQHandler(void) { HAL_UART_IRQHandler(&huart2); }
void RTC_Alarm_IRQHandler(void) { HAL_RTC_AlarmIRQHandler(&hrtc); }
void SUBGHZ_Radio_IRQHandler(void) { HAL_SUBGHZ_IRQHandler(&hsubghz); }
