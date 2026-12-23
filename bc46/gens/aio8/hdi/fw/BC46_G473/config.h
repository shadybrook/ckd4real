/*
 * BC46 Betaflight target config (DRAFT, stage 2, 11 Dec 2026). Not built yet: stage 6 builds it.
 *
 * Base: Betaflight BETAFPVG473_V3 (flown AIO, same STM32G473 pin map). BC46 changes, each checked by
 * bc46/loop/check_bf_config.py against the netlist bc46/gen/bc46.py:
 *   - PA13 stays SWDIO (BETAFPV: PINIO1 VTX power). Keeps a debug path.
 *   - PC4 = RTC6705_POWER_PIN (BETAFPV: LED1). Active-low in Betaflight (rtc6705Enable = IOLo); the board
 *     inverts it with a 2N7002, so the VTX is off until Betaflight enables it, and pit mode cuts its power.
 *   - PA1 = RTC6705 SPICLK (BETAFPV: GYRO_1_CLKIN; BMI270 has no clock input).
 *   - PC10 / PC11 = RTC6705 SPILE (CS) / SPIDATA (BETAFPV: UART4). Soft SPI as MLTYPHF4.
 *   - Only BMI270 / BMP581 drivers; current scale for 0.25 mOhm + INA186A3 (gain 100) = 25 mV/A.
 */

#pragma once

#define FC_TARGET_MCU     STM32G474          // Betaflight builds the G473 as G474 (as BETAFPVG473_V3)

#define BOARD_NAME        BC46_G473
#define MANUFACTURER_ID   CUST

#define USE_ACC
#define USE_GYRO
#define USE_ACCGYRO_BMI270
#define USE_FLASH
#define USE_FLASH_W25Q128FV
#define USE_MAX7456
#define USE_BARO
#define USE_BARO_BMP581
#define USE_VTX_RTC6705
#define USE_VTX_RTC6705_SOFTSPI

#define BEEPER_PIN           PA8
#define MOTOR1_PIN           PB0
#define MOTOR2_PIN           PB1
#define MOTOR3_PIN           PB6
#define MOTOR4_PIN           PB9
#define LED_STRIP_PIN        PB2
#define UART1_TX_PIN         PA9
#define UART2_TX_PIN         PA2
#define UART3_TX_PIN         PB10
#define UART1_RX_PIN         PA10
#define UART2_RX_PIN         PA3
#define UART3_RX_PIN         PB11
#define I2C1_SCL_PIN         PA15
#define I2C1_SDA_PIN         PB7
#define LED0_PIN             PC6
#define SPI1_SCK_PIN         PA5
#define SPI2_SCK_PIN         PB13
#define SPI3_SCK_PIN         PB3
#define SPI1_SDI_PIN         PA6
#define SPI2_SDI_PIN         PB14
#define SPI3_SDI_PIN         PB4
#define SPI1_SDO_PIN         PA7
#define SPI2_SDO_PIN         PB15
#define SPI3_SDO_PIN         PB5
#define ADC_VBAT_PIN         PA4
#define ADC_CURR_PIN         PA0
#define FLASH_CS_PIN         PC13
#define MAX7456_SPI_CS_PIN   PB12
#define GYRO_1_EXTI_PIN      PC15
#define GYRO_1_CS_PIN        PC14
#define RTC6705_CS_PIN       PC10
#define RTC6705_SPI_SDO_PIN  PC11
#define RTC6705_SPICLK_PIN   PA1
#define RTC6705_POWER_PIN    PC4

#define TIMER_PIN_MAPPING \
    TIMER_PIN_MAP( 0, LED_STRIP_PIN,    1,  0 ) \
    TIMER_PIN_MAP( 1, MOTOR1_PIN,       1,  1 ) \
    TIMER_PIN_MAP( 2, MOTOR2_PIN,       1,  2 ) \
    TIMER_PIN_MAP( 3, MOTOR3_PIN,       2,  3 ) \
    TIMER_PIN_MAP( 4, MOTOR4_PIN,       2,  4 )

#define ADC1_DMA_OPT        6
#define ADC2_DMA_OPT        7

#define SERIALRX_UART       SERIAL_PORT_USART3      // on-board ELRS (ESP32-C3 GPIO20/21)
#define SERIALRX_PROVIDER   SERIALRX_CRSF
#define BARO_I2C_INSTANCE   I2CDEV_1
#define MAG_I2C_INSTANCE    I2CDEV_1
#define DEFAULT_BLACKBOX_DEVICE      BLACKBOX_DEVICE_FLASH
#define DEFAULT_DSHOT_BURST          DSHOT_DMAR_OFF
#define DEFAULT_DSHOT_BITBANG        DSHOT_BITBANG_ON
#define DEFAULT_CURRENT_METER_SOURCE CURRENT_METER_ADC
#define DEFAULT_VOLTAGE_METER_SOURCE VOLTAGE_METER_ADC
#define DEFAULT_CURRENT_METER_SCALE  250            // 0.25 mOhm x 100 = 25 mV/A, in 0.1 mV/A units
#define DEFAULT_VOLTAGE_METER_SCALE  110            // 10k / 1k divider
#define BEEPER_INVERTED                              // same low-side 2N7002 as Board C
#define SYSTEM_HSE_MHZ      8

#define MAX7456_SPI_INSTANCE SPI2
#define FLASH_SPI_INSTANCE   SPI3
#define GYRO_1_SPI_INSTANCE  SPI1
