/* RockBLOCK 9603 (Iridium SBD) driver, non-blocking. One session: power up via S1 EN, wait for the
 * supercapacitor, AT&K0, AT+SBDWB (binary MO + checksum), AT+SBDIX, read any MT with AT+SBDRB,
 * check the mailbox again while MT messages are queued, power down. AT commands per the Iridium
 * ISU AT Command Reference; RockBLOCK specifics from Ground Control's docs (19200 8N1, >=500 mA). */
#ifndef FW_IRIDIUM_H
#define FW_IRIDIUM_H

#include "port.h"

#define IRD_MAX_MT 64

typedef enum {
    IRD_OFF, IRD_WARMUP, IRD_K0, IRD_WB, IRD_WB_DATA, IRD_WB_RESULT, IRD_IX, IRD_RB, IRD_CLEAR, IRD_DONE
} ird_step_t;

typedef struct {
    ird_step_t step;
    uint32_t t_step, t_session;
    uint8_t mo[64];
    uint8_t mo_len;
    char line[64];
    uint8_t ln;
    uint8_t attempts;
    bool mo_sent;
    bool clear_zero;        /* AT+SBDD0 answered "0" (cleared); its OK follows */
    int mt_queued;
    bool ix_have;           /* +SBDIX parsed; act on the OK that follows it */
    int ix_mt_st, ix_mt_len;
    /* binary SBDRB reception */
    uint8_t rb[IRD_MAX_MT + 4];
    uint16_t rb_n, rb_want;
    /* results */
    uint8_t mt[IRD_MAX_MT];
    uint8_t mt_len;
    bool mt_ready;          /* a new MT message is in mt[]; the caller clears it */
    uint32_t sessions, failures, mo_ok;
    int last_mo_status;
} iridium_t;

#define IRD_WARMUP_MS 12000u        /* supercap charge ~10 s after power-up (Ground Control) */
#define IRD_STEP_TIMEOUT_MS 5000u
#define IRD_SBDIX_TIMEOUT_MS 60000u
#define IRD_SESSION_MAX_MS 240000u
#define IRD_MAX_ATTEMPTS 3

void iridium_init(iridium_t *s);
/* Start a session sending mo (<= 50 bytes for one credit). Ignored if one is running. */
bool iridium_send(iridium_t *s, const uint8_t *mo, uint8_t n, uint32_t now);
void iridium_poll(iridium_t *s, uint32_t now);
bool iridium_busy(const iridium_t *s);

#endif
