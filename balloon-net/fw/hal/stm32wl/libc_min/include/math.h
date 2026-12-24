/* Minimal math.h for the L1 build (single precision, what src/ uses). Accuracy ~1 ulp-few ulp:
 * checked against the host libm by tests/test_libc_min.c. */
#ifndef LIBC_MIN_MATH_H
#define LIBC_MIN_MATH_H
float logf(float x);
float expf(float x);
float sqrtf(float x);
float cosf(float x);
float sinf(float x);
float fabsf(float x);
float floorf(float x);
#endif
