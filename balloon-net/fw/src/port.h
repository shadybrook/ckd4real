/* Portability shim. The core builds hosted (macOS/Linux tests), freestanding (make arm: compile
 * check), and for the board (make stm32), where hal/stm32wl/libc_min supplies string.h and math.h. */
#ifndef FW_PORT_H
#define FW_PORT_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#if defined(FW_FREESTANDING)
void *memcpy(void *d, const void *s, size_t n);
void *memset(void *d, int c, size_t n);
int memcmp(const void *a, const void *b, size_t n);
size_t strlen(const char *s);
int strcmp(const char *a, const char *b);
float logf(float x);
float expf(float x);
float sqrtf(float x);
float cosf(float x);
float fabsf(float x);
float floorf(float x);
#else
#include <math.h>
#include <string.h>
#endif

#define FW_PI 3.14159265f
#define CLAMP(x, lo, hi) ((x) < (lo) ? (lo) : ((x) > (hi) ? (hi) : (x)))
#define FW_ARRAY_LEN(a) (sizeof(a) / sizeof((a)[0]))

static inline void put_u16(uint8_t *p, uint16_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
static inline void put_u32(uint8_t *p, uint32_t v) { put_u16(p, (uint16_t)v); put_u16(p + 2, (uint16_t)(v >> 16)); }
static inline uint16_t get_u16(const uint8_t *p) { return (uint16_t)(p[0] | (p[1] << 8)); }
static inline uint32_t get_u32(const uint8_t *p) { return get_u16(p) | ((uint32_t)get_u16(p + 2) << 16); }

#endif
