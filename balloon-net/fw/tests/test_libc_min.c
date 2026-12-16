/* Checks hal/stm32wl/libc_min (the board's tiny C library) against the host's libc and libm. */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#undef memcpy   /* macOS fortify macros */
#undef memmove
#undef memset
#define memcpy lm_memcpy
#define memmove lm_memmove
#define memset lm_memset
#define memcmp lm_memcmp
#define strlen lm_strlen
#define strcmp lm_strcmp
#define strncmp lm_strncmp
#define logf lm_logf
#define expf lm_expf
#define sqrtf lm_sqrtf
#define cosf lm_cosf
#define sinf lm_sinf
#define fabsf lm_fabsf
#define floorf lm_floorf
#define LIBC_MIN_NO_STARTUP
#include "../hal/stm32wl/libc_min/libc_min.c"
#undef memcpy
#undef memmove
#undef memset
#undef memcmp
#undef strlen
#undef strcmp
#undef strncmp
#undef logf
#undef expf
#undef sqrtf
#undef cosf
#undef sinf
#undef fabsf
#undef floorf

static int fails, checks;

static void rel(const char *name, float (*f)(float), double (*ref)(double), float lo, float hi, double tol) {
    double worst = 0, at = 0;
    for (int i = 0; i <= 200000; i++) {
        float x = lo + (hi - lo) * (float)i / 200000.0f;
        double r = ref(x), e = fabs((double)f(x) - r) / (fabs(r) > 1e-30 ? fabs(r) : 1.0);
        if (e > worst) { worst = e; at = x; }
    }
    checks++;
    if (worst > tol) { fails++; printf("FAIL %s: rel error %.2g at %g\n", name, worst, at); }
    else printf("%-6s [%g, %g]: worst rel error %.2g\n", name, lo, hi, worst);
}

int main(void) {
    rel("expf", lm_expf, exp, -80, 80, 2e-6);
    rel("logf", lm_logf, log, 1e-6f, 1e6f, 2e-6);
    rel("logf", lm_logf, log, 0.5f, 2.0f, 4e-6);   /* near 1: relative error of a small result */
    rel("sqrtf", lm_sqrtf, sqrt, 0, 1e6f, 2e-7);
    rel("cosf", lm_cosf, cos, -100, 100, 1e-5);
    checks++;
    if (lm_floorf(-1.5f) != -2.0f || lm_floorf(2.0f) != 2.0f || lm_floorf(-0.0f) != 0.0f || lm_fabsf(-3.0f) != 3.0f) {
        fails++; printf("FAIL floorf/fabsf\n");
    }
    char a[32] = "balloon-net", b[32];
    lm_memset(b, 'x', sizeof b);
    lm_memcpy(b, a, 12);
    lm_memmove(b + 2, b, 8);
    checks++;
    if (lm_strcmp(a, "balloon-net") || lm_strlen(a) != 11 || lm_memcmp(b, "baballoon-t", 11) || lm_strncmp("abc", "abd", 2) ||
        lm_strcmp("a", "b") >= 0) { fails++; printf("FAIL strings: %.12s\n", b); }
    printf("%d checks, %d failed\n", checks, fails);
    return fails != 0;
}
