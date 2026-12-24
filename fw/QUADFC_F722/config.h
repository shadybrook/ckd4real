/*
 * QUADFC_F722: shared-core Betaflight config for Board C (4", 2-6S) and Board B (1S whoop).
 * Pin map derived from the flown Holybro KAKUTEF7MINIV3 target (Betaflight config repo,
 * HBRO/KAKUTEF7MINIV3), minus its MAX7456 analog OSD and camera-control pin.
 * Not a Betaflight-supported target.
 *
 * Betaflight is free software under the GNU GPL v3 or later.
 */

#pragma once

#define FC_TARGET_MCU     STM32F722

#define BOARD_NAME        QUADFC_F722
#define MANUFACTURER_ID   CUST

#define USE_ACC
#define USE_ACC_SPI_ICM42688P
#define USE_ACC_SPI_ICM42605
#define USE_GYRO
#define USE_GYRO_SPI_ICM42688P
#define USE_GYRO_SPI_ICM42605
#define USE_BARO
#define USE_BARO_BMP581     // on-board U7 (I2C1, 0x47)
#define USE_BARO_BMP388     // breakout fallbacks on the GNSS pads (P7/P8/P11/P12), auto-detected
#define USE_BARO_BMP280
#define USE_BARO_DPS310
#define USE_FLASH
#define USE_FLASH_W25Q128FV

#define BEEPER_PIN           PC8
#define BEEPER_INVERTED
#define LED0_PIN             PD2

#define MOTOR1_PIN           PB0
#define MOTOR2_PIN           PB1
#define MOTOR3_PIN           PB4
#define MOTOR4_PIN           PB5

// UART1: MSP DisplayPort VTX. UART2: CRSF receiver. UART3: GNSS (Board C). UART4/6: spare pads.
#define UART1_TX_PIN         PA9
#define UART1_RX_PIN         PA10
#define UART2_TX_PIN         PA2
#define UART2_RX_PIN         PA3
#define UART3_TX_PIN         PB10
#define UART3_RX_PIN         PB11
#define UART4_TX_PIN         PA0
#define UART4_RX_PIN         PA1
#define UART6_TX_PIN         PC6
#define UART6_RX_PIN         PC7

#define I2C1_SCL_PIN         PB8
#define I2C1_SDA_PIN         PB9

#define SPI1_SCK_PIN         PA5
#define SPI1_SDI_PIN         PA6
#define SPI1_SDO_PIN         PA7
#define SPI2_SCK_PIN         PB13
#define SPI2_SDI_PIN         PB14
#define SPI2_SDO_PIN         PB15

#define GYRO_1_CS_PIN        PB2
#define GYRO_1_EXTI_PIN      PA4
#define FLASH_CS_PIN         PB12

#define ADC_VBAT_PIN         PC0
#define ADC_CURR_PIN         PC1
#define USB_DETECT_PIN       PC9

#define TIMER_PIN_MAPPING \
    TIMER_PIN_MAP( 0, MOTOR1_PIN, 2, 0) \
    TIMER_PIN_MAP( 1, MOTOR2_PIN, 2, 0) \
    TIMER_PIN_MAP( 2, MOTOR3_PIN, 1, 0) \
    TIMER_PIN_MAP( 3, MOTOR4_PIN, 1, 0)

#define ADC1_DMA_OPT                 1

#define BARO_I2C_INSTANCE            I2CDEV_1
#define MAG_I2C_INSTANCE             I2CDEV_1
#define GYRO_1_SPI_INSTANCE          SPI1
#define FLASH_SPI_INSTANCE           SPI2

#define DEFAULT_BLACKBOX_DEVICE      BLACKBOX_DEVICE_FLASH
#define DEFAULT_DSHOT_BURST          DSHOT_DMAR_ON
#define DEFAULT_CURRENT_METER_SOURCE CURRENT_METER_ADC
#define DEFAULT_VOLTAGE_METER_SOURCE VOLTAGE_METER_ADC
// VBAT divider 10k / 1k gives Betaflight's default scale of 110. Current scale is set per ESC on the bench.
#define DEFAULT_VOLTAGE_METER_SCALE  110
// Measured on the built board; CW0 until then (see BRINGUP.md).
#define GYRO_1_ALIGN                 CW0_DEG
