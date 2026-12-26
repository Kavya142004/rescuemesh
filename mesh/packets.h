/* All packets are bytes in a fixed order, so every computer understands them.
 * The first byte is the kind, the second byte is the station that sends the packet.
 *
 * HELLO    'H' me                      then for each neighbour: id, how many % of its hellos arrive here
 * LINKS    'L' me origin number(4)     then for each neighbour of the origin: id, cost
 * MESSAGE  'M' me next id(4) from to priority receipt attempt hops, way(MAX_HOPS), text
 * GOT IT   'G' me next id(4) receipt attempt hops
 *
 * Every packet between stations ends with a seal: a counter(4) and a signature(8), see seal.c. Without the secret key
 * nobody can take part, and an old packet that somebody recorded and sends again has an old counter.
 *
 * Between a station and the application (this is the phone at the station):
 * WRITE    'W' 0  id(4) to priority, text          the application gives a message to the station
 * BATTERY  'B' 0  level                              how full the battery is, 0 to 100
 * EVENT    'E' me what id(4) from hops, way, text  'D' message arrived here, 'R' the receipt is back
 * STATE    'S' me waiting                          then for each station: next station, cost, cost of my link
 */
#ifndef PACKETS_H
#define PACKETS_H

#include <stdint.h>

#define MAX_STATIONS 32 /* the numbers 1 to 31, 0 means nobody */
#define MAX_HOPS 16
#define MAX_TEXT 200
#define MAX_PACKET 512
#define MESSAGE_HEAD 13 /* bytes before the way */

static inline void put_number(uint8_t *place, uint32_t value)
{
    for (int i = 0; i < 4; i++)
        place[i] = (uint8_t)(value >> (24 - 8 * i));
}

static inline uint32_t get_number(const uint8_t *place)
{
    return (uint32_t)place[0] << 24 | (uint32_t)place[1] << 16 | (uint32_t)place[2] << 8 | place[3];
}

#endif
