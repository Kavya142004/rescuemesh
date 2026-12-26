/* Small tests without a framework: make test */
#include <assert.h>
#include <stdio.h>
#include <string.h>

#include "routes.h"
#include "seal.h"

static uint8_t cost[MAX_STATIONS][MAX_STATIONS];

static void link_both(int a, int b, uint8_t value)
{
    cost[a][b] = cost[b][a] = value;
}

int main(void)
{
    Routes r;

    link_both(1, 2, 10);
    link_both(2, 3, 10);
    link_both(1, 3, 40); /* direct, but a bad link */
    link_both(3, 4, 12);
    find_routes(cost, 1, &r);
    assert(r.next[3] == 2 && r.cost[3] == 20); /* two good links are better than one bad link */
    assert(r.next[4] == 2 && r.cost[4] == 32);
    assert(r.next[1] == 0 && r.cost[1] == 0);
    assert(r.next[5] == 0 && r.cost[5] == NO_WAY);

    link_both(2, 3, 0); /* the link breaks, the direct way is still there */
    find_routes(cost, 1, &r);
    assert(r.next[3] == 3 && r.next[4] == 3 && r.cost[4] == 52);

    cost[3][1] = 0; /* 3 does not hear 1 any more, so the link does not count */
    find_routes(cost, 1, &r);
    assert(r.next[3] == 0 && r.next[4] == 0 && r.next[2] == 2);

    uint8_t bytes[4];
    put_number(bytes, 4000000001u);
    assert(get_number(bytes) == 4000000001u);

    /* The longest line of stations still fits into the numbers */
    memset(cost, 0, sizeof cost);
    for (int i = 1; i < MAX_STATIONS - 1; i++)
        link_both(i, i + 1, 111);
    find_routes(cost, 1, &r);
    assert(r.next[31] == 2 && r.cost[31] == 30 * 111);

    /* The first values of the official test list of SipHash-2-4 */
    uint8_t key[KEY_SIZE], data[15];
    assert(read_key("000102030405060708090a0b0c0d0e0f", key) == 1);
    for (uint8_t i = 0; i < 15; i++)
        data[i] = i;
    assert(siphash(data, 0, key) == 0x726fdb47dd0e0e31u);
    assert(siphash(data, 1, key) == 0x74f839c593dc67fdu);
    assert(siphash(data, 15, key) == 0xa129ca6149be45e5u);
    data[3] ^= 1; /* one bit is different */
    assert(siphash(data, 15, key) != 0xa129ca6149be45e5u);
    assert(read_key("0001", key) == 0 && read_key("x00102030405060708090a0b0c0d0e0f", key) == 0);

    puts("routes and signatures: all tests passed");
    return 0;
}
