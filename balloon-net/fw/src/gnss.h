/* GNSS: NMEA GGA/RMC parser (ATGM336H or u-blox MAX-M10S) and the airborne-mode set-up. */
#ifndef FW_GNSS_H
#define FW_GNSS_H

#include "port.h"

typedef struct {
    bool valid;          /* a fix has been received; the app ages it out (power_fix_max_age_ms) */
    bool locked;         /* the receiver's latest GGA had a fix */
    float lat, lon;      /* degrees */
    float alt_m;         /* above mean sea level */
    uint8_t sats;
    uint32_t unix;       /* from RMC date + GGA/RMC time; 0 until the first RMC with a date */
    uint32_t fix_ms;     /* board_millis() of the last valid GGA */
    float vz_mps;        /* vertical speed, smoothed from successive fixes */
} gnss_fix_t;

typedef struct {
    char line[96];
    uint8_t n;
    gnss_fix_t fix;
    uint32_t date_days;  /* days since 1970 from the last RMC */
    float last_alt;
    uint32_t last_alt_ms;
    bool have_last;
    uint32_t clock_unix, clock_ms;   /* latest receiver time (RMC or GGA) and the board_millis() it came at */
} gnss_t;

void gnss_init(gnss_t *g);
/* Feed one received byte; returns true when a GGA updated the fix. now_ms = board_millis(). */
bool gnss_feed(gnss_t *g, char c, uint32_t now_ms);
/* Build the airborne-mode command: ATGM336H ($PCAS11,5) or u-blox UBX-CFG-VALSET NAVSPG-DYNMODEL=6.
 * Returns the length written to out (<= 32). VERIFY both against the receivers' manuals on the bench. */
size_t gnss_airborne_cmd(bool ublox, uint8_t *out);
uint32_t days_from_civil(int y, unsigned m, unsigned d);

#endif
