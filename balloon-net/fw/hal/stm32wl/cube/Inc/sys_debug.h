/* Debug probe lines are not fitted on the L1: the radio driver's probe macros do nothing. */
#ifndef __SYS_DEBUG_H__
#define __SYS_DEBUG_H__
#include "platform.h"
#define PROBE_GPIO_WRITE(gpio, n, x)
#define PROBE_GPIO_SET_LINE(gpio, n)
#define PROBE_GPIO_RST_LINE(gpio, n)
#endif
