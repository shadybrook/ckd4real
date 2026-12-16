/* SHA-256 (FIPS 180-4) and HMAC-SHA256 (RFC 2104), small and table-light. */
#ifndef FW_SHA256_H
#define FW_SHA256_H

#include "port.h"

typedef struct { uint32_t h[8]; uint8_t buf[64]; uint64_t len; size_t n; } sha256_t;

void sha256_init(sha256_t *s);
void sha256_update(sha256_t *s, const uint8_t *d, size_t n);
void sha256_final(sha256_t *s, uint8_t out[32]);
void hmac_sha256(const uint8_t *key, size_t klen, const uint8_t *msg, size_t mlen, uint8_t out[32]);

#endif
