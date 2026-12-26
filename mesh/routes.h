#ifndef ROUTES_H
#define ROUTES_H

#include "packets.h"

#define NO_WAY 60000

/* cost[a][b] is the cost of the link from a to b, 0 means there is no link. */
typedef struct {
    uint8_t next[MAX_STATIONS];  /* the neighbour that gets a message for this station, 0: no way */
    uint16_t cost[MAX_STATIONS]; /* cost of the whole way */
} Routes;

void find_routes(uint8_t cost[MAX_STATIONS][MAX_STATIONS], int me, Routes *routes);

#endif
