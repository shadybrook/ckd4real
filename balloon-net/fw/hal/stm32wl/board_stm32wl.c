/* L1 board (Wio-E5 = STM32WLE5JC) implementation of board.h, on STM32CubeWL (HAL + SubGHz_Phy).
 *
 * STATUS: builds into the flashable image with `make -C fw stm32` (ST's HAL + SubGHz_Phy from
 * fw/third_party, set-up code in cube/). Not yet run on a board: bring-up steps in fw/README.md.
 * The flight logic in src/ is tested on the host (make -C fw test) against hal/sim/board_sim.c.
 *
 * Pins (from hw/board_spec.py; module pin in brackets), as set up in cube/Src/mx_init.c:
 *   GPIO out: PC1 M1_IN1 [12], PB6 M1_IN2 [10], PB5 M2_IN1 [11], PB7 M2_IN2 [9], PC0 DRV_SLEEP [13],
 *             PB10 CUT1 [20], PB14 CUT2 [26] (pull-down, default low), PB15 SAT_EN [5] (default low),
 *             GNSS_EN_N [23] = PA0 (default low = GNSS on; Wio-E5 / LoRa-E5 datasheet pin table)
 *   EXTI:     PB9 HALL [25], falling edge, pull-up (100k on board) -> doser pulses
 *   GPIO in:  PA15 VALVE_HALL [6], pull-up; low = closed
 *   USART2:   PA2/PA3 [19/18] 9600 8N1, RX interrupt into a ring (GNSS)
 *   USART1:   PA9/PA10 [21/27] 19200 8N1, RX interrupt into a ring (RockBLOCK via S1, or debug)
 *   ADC:      PB3 VBAT_SENSE [8], PB4 VSOL_SENSE [7] (1M/1M dividers), VREFINT, TEMPSENSOR
 *   IWDG:     ~8 s timeout; RTC + LPTIM for STOP2 sleep between ticks
 *   Radio:    SubGHz_Phy, 865.0625 MHz (IN865 band), LoRa SF10 BW125 CR4/5, +22 dBm (RFO_HP)
 *   Flash:    last 64 KB as the flight log ring; one 2 KB page at 0x0803F800 for id + HMAC key
 */
#ifdef USE_HAL_DRIVER

#include "../../src/board.h"
#include "main.h"     /* CubeMX: handles huart1, huart2, hadc, hiwdg, pin defines */
#include "radio.h"    /* SubGHz_Phy */
#include "stm32_timer.h"
#include "stm32wlxx_ll_pwr.h"

#define GNSS_EN_N_PORT GPIOA    /* module pin 23 = PA0 */
#define GNSS_EN_N_PIN GPIO_PIN_0

extern UART_HandleTypeDef huart1, huart2;
extern ADC_HandleTypeDef hadc;
extern IWDG_HandleTypeDef hiwdg;

typedef struct { volatile uint8_t b[512]; volatile uint16_t h, t; } ring_t;
static ring_t gnss_rx, sat_rx;
static uint8_t rx1, rx2;
static volatile uint32_t doser_pulses;
static volatile bool radio_busy;
static uint8_t radio_rx[64];
static volatile int radio_rx_len;
static volatile int16_t radio_rssi;

static void rput(ring_t *r, uint8_t c) { uint16_t n = (uint16_t)((r->h + 1) % sizeof r->b); if (n != r->t) { r->b[r->h] = c; r->h = n; } }
static int rget(ring_t *r) { if (r->t == r->h) return -1; int c = r->b[r->t]; r->t = (uint16_t)((r->t + 1) % sizeof r->b); return c; }

void HAL_UART_RxCpltCallback(UART_HandleTypeDef *h) {
    if (h == &huart2) { rput(&gnss_rx, rx2); HAL_UART_Receive_IT(&huart2, &rx2, 1); }
    if (h == &huart1) { rput(&sat_rx, rx1); HAL_UART_Receive_IT(&huart1, &rx1, 1); }
}

void HAL_GPIO_EXTI_Callback(uint16_t pin) { if (pin == GPIO_PIN_9) doser_pulses++; }

/* ------------------------------------------------------------------ radio */
static RadioEvents_t ev;
/* Listening: continuous by day; at night 50 ms listen / 290 ms sleep (about 15 %) with a 48-symbol
 * (393 ms) preamble, which spans sleep + 2 listens (Semtech AN1200.36). Units: 15.625 us radio steps. */
#define RXDC_RX_STEPS 3200u      /* 50 ms */
#define RXDC_SLEEP_STEPS 18560u  /* 290 ms */
static volatile bool radio_night;
static void radio_config(void) {
    uint16_t pre = radio_night ? 48 : 8;
    Radio.SetTxConfig(MODEM_LORA, 22, 0, 0 /* 125 kHz */, 10, 1 /* 4/5 */, pre, false, true, false, 0, false, 3000);
    Radio.SetRxConfig(MODEM_LORA, 0, 10, 1, 0, pre, 0, false, 0, true, false, 0, false, true);
}
static void radio_listen(void) {
    if (radio_night) Radio.SetRxDutyCycle(RXDC_RX_STEPS, RXDC_SLEEP_STEPS);
    else Radio.Rx(0);
}
static void on_tx_done(void) { radio_busy = false; radio_listen(); }
static void on_tx_timeout(void) { radio_busy = false; radio_listen(); }
static void on_rx_done(uint8_t *p, uint16_t n, int16_t rssi, int8_t snr) {
    (void)snr;
    if (n <= sizeof radio_rx && !radio_rx_len) { memcpy(radio_rx, p, n); radio_rssi = rssi; radio_rx_len = n; }
    radio_listen();
}
static void on_rx_error(void) { radio_listen(); }

void board_radio_mode(bool night) {
    if (night == radio_night) return;
    radio_night = night;
    if (radio_busy) return;   /* mid-transmission: on_tx_done listens in the new mode, the next send reconfigures */
    HAL_NVIC_DisableIRQ(SUBGHZ_Radio_IRQn);   /* the RX callbacks also drive the radio */
    Radio.Standby();
    radio_config();
    radio_listen();
    HAL_NVIC_EnableIRQ(SUBGHZ_Radio_IRQn);
}

void board_radio_init(void) {   /* call from main() after MX_SubGHz_Phy_Init() */
    ev.TxDone = on_tx_done; ev.TxTimeout = on_tx_timeout; ev.RxDone = on_rx_done;
    ev.RxTimeout = on_rx_error; ev.RxError = on_rx_error;
    Radio.Init(&ev);
    Radio.SetChannel(865062500);
    radio_config();
    Radio.SetMaxPayloadLength(MODEM_LORA, 64);
    radio_listen();
    HAL_UART_Receive_IT(&huart1, &rx1, 1);
    HAL_UART_Receive_IT(&huart2, &rx2, 1);
}

bool board_radio_send(const uint8_t *d, size_t n) {
    if (radio_busy) return false;
    radio_busy = true;
    HAL_NVIC_DisableIRQ(SUBGHZ_Radio_IRQn);
    Radio.Standby();
    radio_config();   /* the preamble follows the current day/night mode */
    Radio.Send((uint8_t *)d, (uint8_t)n);
    HAL_NVIC_EnableIRQ(SUBGHZ_Radio_IRQn);
    return true;
}

int board_radio_recv(uint8_t *d, size_t max, int16_t *rssi) {
    int n = radio_rx_len;
    if (!n || (size_t)n > max) return 0;
    memcpy(d, radio_rx, (size_t)n);
    *rssi = radio_rssi;
    radio_rx_len = 0;
    return n;
}

/* ------------------------------------------------------------------ the rest of board.h */
/* The RTC (LSE) keeps time through STOP2; SysTick does not. */
uint32_t board_millis(void) { return UTIL_TIMER_GetCurrentTime(); }
void board_watchdog_kick(void) { HAL_IWDG_Refresh(&hiwdg); }
void board_drv_sleep(bool sleep) { HAL_GPIO_WritePin(GPIOC, GPIO_PIN_0, sleep ? GPIO_PIN_RESET : GPIO_PIN_SET); }

void board_motor(int motor, int dir) {   /* DRV8837: IN1/IN2 = 10 forward, 01 reverse, 00 coast */
    GPIO_TypeDef *p1 = motor == MOTOR_DOSER ? GPIOC : GPIOB, *p2 = GPIOB;
    uint16_t in1 = motor == MOTOR_DOSER ? GPIO_PIN_1 : GPIO_PIN_5, in2 = motor == MOTOR_DOSER ? GPIO_PIN_6 : GPIO_PIN_7;
    HAL_GPIO_WritePin(p1, in1, dir > 0 ? GPIO_PIN_SET : GPIO_PIN_RESET);
    HAL_GPIO_WritePin(p2, in2, dir < 0 ? GPIO_PIN_SET : GPIO_PIN_RESET);
}

uint32_t board_doser_pulses(void) { return doser_pulses; }
bool board_valve_closed(void) { return HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_15) == GPIO_PIN_RESET; }
void board_cutdown(int which, bool on) {
    HAL_GPIO_WritePin(GPIOB, which == CUT_NECK ? GPIO_PIN_10 : GPIO_PIN_14, on ? GPIO_PIN_SET : GPIO_PIN_RESET);
}
void board_gnss_power(bool on) {
    if (!on) {   /* no back-feed into the unpowered receiver: park PA2 (TX) low, PA3 as a pulled-down input */
        HAL_UART_DeInit(&huart2);
        GPIO_InitTypeDef g = {GPIO_PIN_2, GPIO_MODE_OUTPUT_PP, GPIO_NOPULL, GPIO_SPEED_FREQ_LOW, 0};
        HAL_GPIO_Init(GPIOA, &g);
        HAL_GPIO_WritePin(GPIOA, GPIO_PIN_2, GPIO_PIN_RESET);
        GPIO_InitTypeDef r = {GPIO_PIN_3, GPIO_MODE_INPUT, GPIO_PULLDOWN, GPIO_SPEED_FREQ_LOW, 0};
        HAL_GPIO_Init(GPIOA, &r);
        HAL_GPIO_WritePin(GNSS_EN_N_PORT, GNSS_EN_N_PIN, GPIO_PIN_SET);
    } else {
        HAL_GPIO_WritePin(GNSS_EN_N_PORT, GNSS_EN_N_PIN, GPIO_PIN_RESET);
        HAL_UART_Init(&huart2);   /* MSP init restores PA2/PA3 to USART2 */
        HAL_UART_Receive_IT(&huart2, &rx2, 1);
    }
}

/* ------------------------------------------------------------------ idle */
static UTIL_TIMER_Object_t wake_timer;
static volatile bool woke;
static void on_wake(void *ctx) { (void)ctx; woke = true; }

void board_idle(uint32_t ms, bool deep) {
    static bool made;
    if (!made) { UTIL_TIMER_Create(&wake_timer, 1000, UTIL_TIMER_ONESHOT, on_wake, NULL); made = true; }
    if (!deep) {   /* Sleep mode: SysTick wakes the core every ms; UART and EXTI interrupts keep working */
        uint32_t t0 = board_millis();
        while (board_millis() - t0 < ms) __WFI();
        return;
    }
    /* STOP2: RTC alarm (wake timer) or the radio IRQ wakes us. Nothing needs a UART (power_step checks),
     * GPIO outputs hold their level, the IWDG keeps counting (ms <= 1000, timeout 8 s). */
    woke = false;
    UTIL_TIMER_StartWithPeriod(&wake_timer, ms);
    HAL_SuspendTick();
    LL_PWR_ClearFlag_C1STOP_C1STB();
    HAL_PWREx_EnterSTOP2Mode(PWR_STOPENTRY_WFI);
    /* back on MSI (the wake-up clock); restore the 48 MHz tree as ST's examples' clock config */
    SystemClock_Config();
    HAL_ResumeTick();
    if (!woke) UTIL_TIMER_Stop(&wake_timer);
}
void board_gnss_write(const uint8_t *d, size_t n) { HAL_UART_Transmit(&huart2, (uint8_t *)d, (uint16_t)n, 100); }
int board_gnss_getc(void) { return rget(&gnss_rx); }

void board_sat_power(bool on) {
    if (!on) {   /* no back-feed: park PA9 low before cutting the modem's supply */
        HAL_UART_DeInit(&huart1);
        GPIO_InitTypeDef g = {GPIO_PIN_9, GPIO_MODE_OUTPUT_PP, GPIO_NOPULL, GPIO_SPEED_FREQ_LOW, 0};
        HAL_GPIO_Init(GPIOA, &g);
        HAL_GPIO_WritePin(GPIOA, GPIO_PIN_9, GPIO_PIN_RESET);
    } else {
        HAL_UART_Init(&huart1);   /* MSP init restores PA9/PA10 to USART1 */
        HAL_UART_Receive_IT(&huart1, &rx1, 1);
    }
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_15, on ? GPIO_PIN_SET : GPIO_PIN_RESET);
}
void board_sat_write(const uint8_t *d, size_t n) { HAL_UART_Transmit(&huart1, (uint8_t *)d, (uint16_t)n, 200); }
int board_sat_getc(void) { return rget(&sat_rx); }

static uint32_t adc_raw(uint32_t channel) {   /* averaged over 4 conversions */
    ADC_ChannelConfTypeDef c = {0};
    c.Channel = channel;
    c.Rank = ADC_REGULAR_RANK_1;
    c.SamplingTime = ADC_SAMPLINGTIME_COMMON_1;
    if (HAL_ADC_ConfigChannel(&hadc, &c) != HAL_OK) return 0;
    uint32_t sum = 0;
    for (int i = 0; i < 4; i++) {
        HAL_ADC_Start(&hadc);
        HAL_ADC_PollForConversion(&hadc, 10);
        sum += HAL_ADC_GetValue(&hadc);
        HAL_ADC_Stop(&hadc);
    }
    return sum / 4u;
}

/* The ADC reference is the 3.3 V rail, which sags with a cold cell and a busy modem. Measure it against
 * VREFINT (factory-calibrated in system memory) on every reading instead of assuming 3300 mV. */
static uint32_t vdda_mv(void) {
    uint32_t r = adc_raw(ADC_CHANNEL_VREFINT);
    return r ? __HAL_ADC_CALC_VREFANALOG_VOLTAGE(r, ADC_RESOLUTION_12B) : 3300u;
}

static uint16_t pin_mv(uint32_t channel) {
    uint32_t vref = vdda_mv();
    return (uint16_t)__HAL_ADC_CALC_DATA_TO_VOLTAGE(vref, adc_raw(channel), ADC_RESOLUTION_12B);
}

uint16_t board_vbat_mv(void) { return (uint16_t)(2u * pin_mv(ADC_CHANNEL_2)); }   /* PB3, 1M/1M divider */
uint16_t board_vsol_mv(void) { return (uint16_t)(2u * pin_mv(ADC_CHANNEL_3)); }   /* PB4, 1M/1M divider */
int8_t board_temp_c(void) {   /* die temperature, factory two-point calibration */
    uint32_t vref = vdda_mv();
    int32_t t = __HAL_ADC_CALC_TEMPERATURE(vref, adc_raw(ADC_CHANNEL_TEMPSENSOR), ADC_RESOLUTION_12B);
    return (int8_t)CLAMP(t, -100, 120);
}

/* Flight log: append-only ring of 56-byte records (50 + 6 header) in the last 64 KB of flash.
 * Erase-ahead one page before the write pointer reaches it. Recovered boards are read over SWD. */
#define LOG_BASE 0x08030000u
#define LOG_SIZE 0x0000F800u
#define LOG_REC 56u
static uint32_t log_off;
static bool log_found;
#define LOG_SLOTS (LOG_SIZE / LOG_REC)
/* After a reset, carry on after the newest record instead of overwriting from the start: the first
 * erased slot that follows a written one is where the ring's head is. */
static void log_find_head(void) {
    for (uint32_t i = 0; i < LOG_SLOTS; i++) {
        const uint8_t *cur = (const uint8_t *)(LOG_BASE + i * LOG_REC);
        const uint8_t *prev = (const uint8_t *)(LOG_BASE + ((i + LOG_SLOTS - 1) % LOG_SLOTS) * LOG_REC);
        if (cur[0] == 0xFF && prev[0] == 0xA5) { log_off = i * LOG_REC; return; }
    }
    log_off = 0;   /* blank (or completely full) log */
}

bool board_log_append(const uint8_t *d, size_t n) {
    if (!log_found) { log_find_head(); log_found = true; }
    uint8_t rec[LOG_REC] = {0xA5, 0x5A, (uint8_t)n};
    memcpy(rec + 6, d, n < LOG_REC - 6 ? n : LOG_REC - 6);
    uint32_t addr = LOG_BASE + log_off;
    HAL_FLASH_Unlock();
    /* erase a page when the record starts in it, or straddles into it, and it is not blank */
    uint32_t end = addr + LOG_REC - 1;
    if (addr % FLASH_PAGE_SIZE == 0 || end / FLASH_PAGE_SIZE != addr / FLASH_PAGE_SIZE) {
        uint32_t pg = addr % FLASH_PAGE_SIZE == 0 ? addr : end - end % FLASH_PAGE_SIZE;
        FLASH_EraseInitTypeDef e = {FLASH_TYPEERASE_PAGES, (pg - FLASH_BASE) / FLASH_PAGE_SIZE, 1};
        uint32_t bad;
        HAL_FLASHEx_Erase(&e, &bad);
    }
    for (uint32_t i = 0; i < LOG_REC; i += 8) {
        uint64_t w;
        memcpy(&w, rec + i, 8);
        HAL_FLASH_Program(FLASH_TYPEPROGRAM_DOUBLEWORD, addr + i, w);
    }
    HAL_FLASH_Lock();
    log_off = (log_off + LOG_REC) % (LOG_SLOTS * LOG_REC);
    return true;
}

#define KEY_PAGE 0x0803F800u   /* id u16 at +0, 32-byte HMAC key at +8, written at provisioning */
void board_hmac_key(uint8_t key[32]) { memcpy(key, (const void *)(KEY_PAGE + 8), 32); }
uint16_t board_id(void) { return *(const uint16_t *)KEY_PAGE; }
uint32_t board_random(void) { return Radio.Random(); }   /* SX126x wideband RSSI noise */

#endif
