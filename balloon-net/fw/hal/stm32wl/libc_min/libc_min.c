/* The few C library functions the L1 firmware and ST's HAL/radio code call, so the Homebrew
 * arm-none-eabi-gcc (no newlib) can link the image. Tested on the host by tests/test_libc_min.c. */
#include <stdint.h>
#include <string.h>
#include <math.h>

#define f f

/* ------------------------------------------------------------------ memory and strings */
void *memcpy(void *d, const void *s, size_t n) {
    uint8_t *a = d;
    const uint8_t *b = s;
    while (n--) *a++ = *b++;
    return d;
}

void *memmove(void *d, const void *s, size_t n) {
    uint8_t *a = d;
    const uint8_t *b = s;
    if (a < b) while (n--) *a++ = *b++;
    else { a += n; b += n; while (n--) *--a = *--b; }
    return d;
}

void *memset(void *d, int c, size_t n) {
    uint8_t *a = d;
    while (n--) *a++ = (uint8_t)c;
    return d;
}

int memcmp(const void *x, const void *y, size_t n) {
    const uint8_t *a = x, *b = y;
    for (; n; n--, a++, b++) if (*a != *b) return *a - *b;
    return 0;
}

size_t strlen(const char *s) {
    const char *p = s;
    while (*p) p++;
    return (size_t)(p - s);
}

int strcmp(const char *a, const char *b) {
    while (*a && *a == *b) { a++; b++; }
    return (unsigned char)*a - (unsigned char)*b;
}

int strncmp(const char *a, const char *b, size_t n) {
    for (; n; n--, a++, b++) {
        if (*a != *b) return (unsigned char)*a - (unsigned char)*b;
        if (!*a) break;
    }
    return 0;
}

/* ------------------------------------------------------------------ single-precision math */
typedef union { float f; uint32_t u; } fbits;

float fabsf(float x) { fbits b = {x}; b.u &= 0x7fffffffu; return b.f; }

float floorf(float x) {
    if (!(fabsf(x) < 8388608.0f)) return x;   /* already integral, inf or nan */
    float i = (float)(int32_t)x;
    return i > x ? i - 1.0f : i;
}

float sqrtf(float x) {
    if (!(x > 0.0f)) return x == 0.0f ? x : (x - x) / (x - x);   /* 0, or nan for x < 0 */
    fbits b = {x};
    if (b.u >= 0x7f800000u) return x;
    b.u = 0x1fbd1df5u + (b.u >> 1);
    float y = b.f;
    for (int i = 0; i < 4; i++) y = 0.5f * (y + x / y);
    return y;
}

float expf(float x) {
    if (x != x) return x;
    if (x > 88.7f) { fbits b = {0}; b.u = 0x7f800000u; return b.f; }
    if (x < -103.9f) return 0.0f;
    const float ln2_hi = 0.693145751953125f, ln2_lo = 1.42860682030941723212e-6f;
    float kf = x * 1.4426950408889634f;
    int32_t k = (int32_t)(kf + (kf >= 0 ? 0.5f : -0.5f));
    float r = (x - (float)k * ln2_hi) - (float)k * ln2_lo;   /* |r| <= ln2/2 */
    float p = 1.0f + r * (1.0f + r * (0.5f + r * (1.0f / 6 + r * (1.0f / 24 + r * (1.0f / 120 + r * (1.0f / 720 + r * (1.0f / 5040)))))));
    /* scale by 2^k in two steps so subnormal results stay finite */
    int32_t k1 = k / 2, k2 = k - k1;
    fbits s1, s2;
    s1.u = (uint32_t)(k1 + 127) << 23;
    s2.u = (uint32_t)(k2 + 127) << 23;
    return p * s1.f * s2.f;
}

float logf(float x) {
    if (x != x || x < 0.0f) return (x - x) / (x - x);
    if (x == 0.0f) { fbits b = {0}; b.u = 0xff800000u; return b.f; }
    fbits b = {x};
    if (b.u >= 0x7f800000u) return x;
    int32_t e = 0;
    if (b.u < 0x00800000u) { b.f *= 16777216.0f; e = -24; }   /* subnormal */
    e += (int32_t)(b.u >> 23) - 127;
    b.u = (b.u & 0x007fffffu) | 0x3f800000u;   /* m in [1, 2) */
    float m = b.f;
    if (m > 1.41421356f) { m *= 0.5f; e++; }
    float f = m - 1.0f, s = f / (2.0f + f), z = s * s;
    float r = 2.0f * s * (1.0f + z * (1.0f / 3 + z * (1.0f / 5 + z * (1.0f / 7 + z * (1.0f / 9 + z * (1.0f / 11))))));
    return (float)e * 0.693145751953125f + ((float)e * 1.42860682030941723212e-6f + r);
}

/* cos/sin on |r| <= pi/4 after Cody-Waite reduction; fine for the arguments the firmware uses (< 1e4) */
static float k_cos(float r) {
    float z = r * r;
    return 1.0f + z * (-0.5f + z * (1.0f / 24 + z * (-1.0f / 720 + z * (1.0f / 40320 + z * (-1.0f / 3628800)))));
}
static float k_sin(float r) {
    float z = r * r;
    return r * (1.0f + z * (-1.0f / 6 + z * (1.0f / 120 + z * (-1.0f / 5040 + z * (1.0f / 362880)))));
}
static float reduce(float x, int32_t *q) {
    float kf = x * 0.63661977236758134f;
    int32_t k = (int32_t)(kf + (kf >= 0 ? 0.5f : -0.5f));
    *q = k & 3;
    return ((x - (float)k * 1.5703125f) - (float)k * 4.8351287841796875e-4f) - (float)k * 3.13916473e-07f;
}

float cosf(float x) {
    int32_t q;
    float r = reduce(x, &q);
    switch (q) {
    case 0: return k_cos(r);
    case 1: return -k_sin(r);
    case 2: return -k_cos(r);
    default: return k_sin(r);
    }
}

float sinf(float x) {
    int32_t q;
    float r = reduce(x, &q);
    switch (q) {
    case 0: return k_sin(r);
    case 1: return k_cos(r);
    case 2: return -k_sin(r);
    default: return -k_cos(r);
    }
}

/* ------------------------------------------------------------------ start-up hook (startup_stm32wle5xx.s) */
#ifndef LIBC_MIN_NO_STARTUP   /* the host test leaves it out */
extern void (*__preinit_array_start[])(void) __attribute__((weak));
extern void (*__preinit_array_end[])(void) __attribute__((weak));
extern void (*__init_array_start[])(void) __attribute__((weak));
extern void (*__init_array_end[])(void) __attribute__((weak));

void __libc_init_array(void) {
    for (void (**f)(void) = __preinit_array_start; f < __preinit_array_end; f++) (*f)();
    for (void (**f)(void) = __init_array_start; f < __init_array_end; f++) (*f)();
}
#endif
