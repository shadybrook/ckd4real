/* Board interface: everything the flight logic needs from the hardware. Two implementations:
 *   hal/stm32wl/board_stm32wl.c  L1 board (Wio-E5), on STM32CubeWL HAL + SubGHz_Phy (to finish on the bench)
 *   hal/sim/board_sim.c          host simulator: balloon physics, fake GNSS/RockBLOCK/radio (tests)
 *
 * L1 pin map (hw/board_spec.py; Wio-E5 module pin -> STM32WLE5 pin):
 *   M1_IN1 PC1 (12), M1_IN2 PB6 (10)   DRV8837 #1, sand doser N20
 *   M2_IN1 PB5 (11), M2_IN2 PB7 (9)    DRV8837 #2, vent valve N20
 *   DRV_SLEEP PC0 (13)                 both drivers, high = awake
 *   HALL PB9 (25)                      doser hall switch, open drain, 100k pull-up, 1 pulse per pocket
 *   I2C_SDA PA15 (6)                   valve hall switch (used as a GPIO), low = valve closed
 *   I2C_SCL PB15 (5)                   S1 board EN (used as a GPIO), high = RockBLOCK powered
 *   CUT1_G PB10 (20), CUT2_G PB14 (26) nichrome cut-downs (neck, payload line), high = burn
 *   GNSS_EN_N (23)                     AO3401A GNSS power switch, low = on   (PA0)
 *   USART2 PA2/PA3 (19/18)             GNSS, 9600 8N1 NMEA
 *   USART1 PA9/PA10 (21/27)            debug header J4, or the RockBLOCK via S1 at 19200 8N1
 *   VBAT_SENSE PB3 (8), VSOL_SENSE PB4 (7)  1M/1M dividers, ADC
 */
#ifndef FW_BOARD_H
#define FW_BOARD_H

#include "port.h"

enum { MOTOR_DOSER = 1, MOTOR_VALVE = 2 };
enum { CUT_NECK = 1, CUT_LINE = 2 };

uint32_t board_millis(void);                      /* monotonic ms since boot */
void board_watchdog_kick(void);

void board_drv_sleep(bool sleep);                 /* DRV_SLEEP low = both drivers asleep */
void board_motor(int motor, int dir);             /* dir -1, 0 (coast), +1 */
uint32_t board_doser_pulses(void);                /* cumulative hall pulses, counted in the EXTI ISR */
bool board_valve_closed(void);                    /* valve hall switch active */
void board_cutdown(int which, bool on);

void board_gnss_power(bool on);
void board_gnss_write(const uint8_t *d, size_t n);
int board_gnss_getc(void);                        /* -1 when the RX ring is empty */

void board_sat_power(bool on);                    /* S1 EN; also sets PA9 low before power-off */
void board_sat_write(const uint8_t *d, size_t n);
int board_sat_getc(void);

uint16_t board_vbat_mv(void);
uint16_t board_vsol_mv(void);
int8_t board_temp_c(void);                        /* STM32WL internal sensor */

/* Radio listen mode. night = 48-symbol TX preamble and duty-cycled RX (50 ms listen / 290 ms sleep, about
 * 15 %); day = 8-symbol preamble and continuous RX. A 48-symbol preamble always spans one sleep plus two
 * listen windows, so a sniffing receiver still catches every packet. */
void board_radio_mode(bool night);
bool board_radio_send(const uint8_t *d, size_t n);   /* LoRa SF10/125 kHz, +22 dBm; false if busy */
int board_radio_recv(uint8_t *d, size_t max, int16_t *rssi); /* bytes received, 0 if none */

/* Wait up to ms or until an interrupt. deep = nothing needs a UART or a running motor, so the MCU may enter
 * STOP2 (RTC, radio and GPIO keep running; wake by RTC alarm or radio IRQ). */
void board_idle(uint32_t ms, bool deep);

bool board_log_append(const uint8_t *d, size_t n);   /* flash ring buffer */
void board_hmac_key(uint8_t key[32]);                /* per-balloon key, from the option-byte page */
uint16_t board_id(void);                             /* balloon id (from the key page) */
uint32_t board_random(void);

#endif
