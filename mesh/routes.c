/* Dijkstra's algorithm: the cheapest way from this station to every other station. */
#include "routes.h"

#include <stdbool.h>
#include <string.h>

void find_routes(uint8_t cost[MAX_STATIONS][MAX_STATIONS], int me, Routes *routes)
{
    bool done[MAX_STATIONS] = {false};

    memset(routes->next, 0, sizeof routes->next);
    for (int i = 0; i < MAX_STATIONS; i++)
        routes->cost[i] = NO_WAY;
    routes->cost[me] = 0;

    for (;;) {
        int here = 0;
        for (int i = 1; i < MAX_STATIONS; i++) /* the nearest station that is not done */
            if (!done[i] && routes->cost[i] < NO_WAY && (here == 0 || routes->cost[i] < routes->cost[here]))
                here = i;
        if (here == 0)
            return;
        done[here] = true;

        for (int to = 1; to < MAX_STATIONS; to++) {
            /* Both stations have to say that the link exists. A dead station cannot answer. */
            if (cost[here][to] == 0 || cost[to][here] == 0)
                continue;
            uint16_t whole = (uint16_t)(routes->cost[here] + cost[here][to]);
            if (whole < routes->cost[to]) {
                routes->cost[to] = whole;
                routes->next[to] = here == me ? (uint8_t)to : routes->next[here];
            }
        }
    }
}
