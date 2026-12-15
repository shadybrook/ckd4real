/* SubGHz_Phy configuration for the Wio-E5 (from ST's radio_conf template). */
#ifndef __RADIO_CONF_H__
#define __RADIO_CONF_H__
#include "platform.h"
#include "subghz.h"
#include "stm32_mem.h"
#include "mw_log_conf.h"
#include "radio_board_if.h"
#include "utilities_def.h"
#include "utilities_conf.h"
#include "sys_debug.h"

#define SMPS_DRIVE_SETTING_DEFAULT SMPS_DRV_40
#define SMPS_DRIVE_SETTING_MAX SMPS_DRV_60
#define XTAL_FREQ (32000000UL)
#define XTAL_DEFAULT_CAP_VALUE (0x20UL)
#define TCXO_CTRL_VOLTAGE TCXO_CTRL_1_7V   /* VERIFY against the Wio-E5's TCXO */
#define RF_WAKEUP_TIME (10UL)              /* ms, generous for the TCXO */
#define DCDC_ENABLE (1UL)

#define DBG_GPIO_RADIO_RX(set_rst)
#define DBG_GPIO_RADIO_TX(set_rst)

#ifndef CRITICAL_SECTION_BEGIN
#define CRITICAL_SECTION_BEGIN() UTILS_ENTER_CRITICAL_SECTION()
#endif
#ifndef CRITICAL_SECTION_END
#define CRITICAL_SECTION_END() UTILS_EXIT_CRITICAL_SECTION()
#endif

#define RADIO_INIT MX_SUBGHZ_Init
#define RADIO_DELAY_MS HAL_Delay
#define RADIO_MEMSET8(dest, value, size) UTIL_MEM_set_8(dest, value, size)
#define RADIO_MEMCPY8(dest, src, size) UTIL_MEM_cpy_8(dest, src, size)
#endif
