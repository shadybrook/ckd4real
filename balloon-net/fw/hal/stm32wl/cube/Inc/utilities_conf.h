/* Configuration of ST's Utilities (timer server, mem) for the L1. No trace, no sequencer. */
#ifndef __UTILITIES_CONF_H__
#define __UTILITIES_CONF_H__
#include "cmsis_compiler.h"
#include "stm32_mem.h"
#include "utilities_def.h"

#define VLEVEL_OFF 0
#define VLEVEL_ALWAYS 0
#define VLEVEL_L 1
#define VLEVEL_M 2
#define VLEVEL_H 3
#define TS_OFF 0
#define TS_ON 1
#define T_REG_OFF 0

#define UTIL_PLACE_IN_SECTION(__x__) __attribute__((section(__x__)))
#undef ALIGN
#define ALIGN(n) __attribute__((aligned(n)))

#define UTILS_INIT_CRITICAL_SECTION()
#define UTILS_ENTER_CRITICAL_SECTION() uint32_t primask_bit = __get_PRIMASK(); __disable_irq()
#define UTILS_EXIT_CRITICAL_SECTION() __set_PRIMASK(primask_bit)
#endif
