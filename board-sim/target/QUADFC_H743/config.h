/*
 * Quad-FC pin map, baked into a local Betaflight config.
 * This file is not a Betaflight-supported target and carries no REFERENCE hash.
 *
 * Betaflight is free software. You can redistribute this software and/or
 * modify this software under the terms of the GNU General Public License
 * as published by the Free Software Foundation, either version 3 of the
 * License, or (at your option) any later version.
 */

#pragma once

#define FC_TARGET_MCU     STM32H743

#define BOARD_NAME        QUADFC_H743
#define MANUFACTURER_ID   CUST

#define SYSTEM_HSE_MHZ    8

#define USE_ACC
#define USE_ACC_SPI_ICM42688P
#define USE_GYRO
#define USE_GYRO_SPI_ICM42688P
#define USE_BARO
#define USE_BARO_BMP388
#define USE_FLASH
#define USE_FLASH_M25P16

#define BEEPER_PIN           PE2
#define LED0_PIN             PE3

#define MOTOR1_PIN           PC6
#define MOTOR2_PIN           PC7
#define MOTOR3_PIN           PC8
#define MOTOR4_PIN           PC9

#define UART2_TX_PIN         PD5
#define UART2_RX_PIN         PD6
#define UART3_TX_PIN         PD8
#define UART3_RX_PIN         PD9
#define UART4_TX_PIN         PC10
#define UART4_RX_PIN         PC11
#define UART5_RX_PIN         PD2

#define I2C1_SCL_PIN         PB8
#define I2C1_SDA_PIN         PB9
#define I2C2_SCL_PIN         PB10
#define I2C2_SDA_PIN         PB11

#define SPI1_SCK_PIN         PA5
#define SPI1_SDI_PIN         PA6
#define SPI1_SDO_PIN         PA7
#define SPI2_SCK_PIN         PB13
#define SPI2_SDI_PIN         PB14
#define SPI2_SDO_PIN         PB15

#define GYRO_1_CS_PIN        PC4
#define GYRO_1_EXTI_PIN      PC5
#define FLASH_CS_PIN         PB12

#define ADC_VBAT_PIN         PC0
#define ADC_CURR_PIN         PC1
#define USB_DETECT_PIN       PA9

#define TIMER_PIN_MAPPING \
    TIMER_PIN_MAP(0, MOTOR1_PIN, 2, 0) \
    TIMER_PIN_MAP(1, MOTOR2_PIN, 2, 1) \
    TIMER_PIN_MAP(2, MOTOR3_PIN, 2, 2) \
    TIMER_PIN_MAP(3, MOTOR4_PIN, 2, 3)

#define ADC1_DMA_OPT         8
#define ADC2_DMA_OPT         9

#define BARO_I2C_INSTANCE    I2CDEV_1
#define MAG_I2C_INSTANCE     I2CDEV_2
#define GYRO_1_SPI_INSTANCE  SPI1
#define FLASH_SPI_INSTANCE   SPI2

// The ICM-42688-P orientation on the finished board has not been measured.
#define GYRO_1_ALIGN         CW0_DEG

#define DEFAULT_DSHOT_BITBANG           DSHOT_BITBANG_OFF
#define DEFAULT_RX_FEATURE              FEATURE_RX_SERIAL
#define SERIALRX_PROVIDER               SERIALRX_CRSF
#define SERIALRX_UART                   SERIAL_PORT_USART3
#define DEFAULT_BLACKBOX_DEVICE         BLACKBOX_DEVICE_FLASH
#define DEFAULT_VOLTAGE_METER_SOURCE    VOLTAGE_METER_ADC
#define DEFAULT_CURRENT_METER_SOURCE    CURRENT_METER_ADC
