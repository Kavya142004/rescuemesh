/* The program of one rescue station.
 *
 *     MESH_KEY=<32 hexadecimal digits> ./station <own number> <port of the radio> [fixed]
 *
 * A station knows nothing when it starts. It hears its neighbours, tells everybody about its links and
 * calculates the best ways itself. There is no central computer, so the network repairs itself when a
 * station is lost: the neighbours notice the silence, spread the news, and everybody finds new ways.
 * With "fixed" the ways never change after the start. This is only for the comparison in the benchmark.
 */
#include <arpa/inet.h>
#include <poll.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#include "packets.h"
#include "routes.h"
#include "seal.h"

#define HELLO_TIME 1.0    /* seconds between two hellos */
#define LINKS_TIME 5.0    /* tell the links again, because packets get lost */
#define SILENT 4.0        /* a neighbour is lost after this time without a hello */
#define FORGET 20.0       /* links of a station that nobody confirms any more */
#define ANSWER_TIME 0.3   /* wait for GOT IT, then send again */
#define TRIES 4           /* then the neighbour counts as lost */
#define RECEIPT_TIME 12.0 /* no receipt from the other end: send the message again */
#define QUEUE 64
#define SEEN 512
#define FIXED_AFTER 20.0

typedef struct {
    double heard;     /* time of the last hello, 0: never */
    bool hello;       /* did a hello come in this second? */
    double from_him;  /* how many % of his hellos arrive here (moving average) */
    uint8_t to_him;   /* how many % of my hellos arrive there, he tells me */
} Neighbour;

typedef struct {
    bool used;
    uint32_t id;
    uint8_t from, to, priority;
    bool receipt;     /* the answer "it arrived" on the way back */
    uint8_t attempt;  /* the first station counts how often it started again */
    uint8_t hops, way[MAX_HOPS];
    char text[MAX_TEXT + 1];
    bool sent;        /* only at the first station: on its way, waits for the receipt */
    uint8_t next, tries;
    double time, next_try;
} Message;

typedef struct {
    uint32_t id;
    uint8_t receipt, attempt, hops;
} Seen;

static int me, radio;
static bool fixed;
static double started;
static Neighbour neighbours[MAX_STATIONS];
static uint8_t cost[MAX_STATIONS][MAX_STATIONS]; /* the map: links of all stations */
static uint32_t map_number[MAX_STATIONS];        /* newest LINKS packet of each station */
static double map_time[MAX_STATIONS];
static Routes routes;
static Message queue[QUEUE];
static Seen seen[SEEN];
static int seen_next;
static uint32_t arrived[SEEN];
static int arrived_next;
static bool links_changed;
static uint8_t key[KEY_SIZE];
static uint32_t my_counter, counters[MAX_STATIONS]; /* mine and the last one of every neighbour */
static int battery = 100;

static double now(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (double)t.tv_sec + (double)t.tv_nsec / 1e9;
}

static void transmit(const uint8_t *packet, size_t length) /* packet needs room for the seal */
{
    static double worked;
    if (send(radio, packet, length, 0) >= 0 || worked == 0)
        worked = now();
    else if (now() - worked > 10)
        exit(0); /* the radio program ended, so do not stay behind alone */
}

/* Adds the seal and sends the packet to all stations that can hear it. */
static void transmit_sealed(uint8_t *packet, size_t length)
{
    put_number(packet + length, ++my_counter);
    uint64_t signature = siphash(packet, length + 4, key);
    put_number(packet + length + 4, (uint32_t)(signature >> 32));
    put_number(packet + length + 8, (uint32_t)signature);
    transmit(packet, length + SEAL_SIZE);
}

/* Returns the length without the seal, or 0 when the packet is forged, damaged or old. */
static size_t check_seal(const uint8_t *packet, size_t length)
{
    if (length < 2 + SEAL_SIZE)
        return 0;
    length -= SEAL_SIZE;
    uint64_t signature = (uint64_t)get_number(packet + length + 4) << 32 | get_number(packet + length + 8);
    uint32_t counter = get_number(packet + length);
    if (signature != siphash(packet, length + 4, key) || counter <= counters[packet[1]])
        return 0;
    counters[packet[1]] = counter;
    return length;
}

/* ---------- neighbours and links ---------- */

static void send_hello(void)
{
    uint8_t packet[MAX_PACKET] = {'H', (uint8_t)me};
    size_t length = 2;
    for (int i = 1; i < MAX_STATIONS; i++) {
        Neighbour *n = &neighbours[i];
        n->from_him = 0.8 * n->from_him + (n->hello ? 20 : 0);
        n->hello = false;
        if (n->from_him >= 1) {
            packet[length++] = (uint8_t)i;
            packet[length++] = (uint8_t)n->from_him;
        }
    }
    transmit_sealed(packet, length);
}

/* The cost of a link is the expected number of transmissions, times 10. When 50% arrive in one direction
 * and 80% in the other, a message with its answer needs 1 / (0.5 * 0.8) = 2.5 transmissions: cost 25. */
static uint8_t link_cost(const Neighbour *n)
{
    if (n->heard == 0 || now() - n->heard > SILENT || n->from_him < 30 || n->to_him < 30)
        return 0;
    double transmissions = 100.0 * 100.0 / (n->from_him * n->to_him);
    /* A station with a weak battery makes its links expensive. Others then use it only when there is no other way. */
    double weak = battery >= 50 ? 1 : battery >= 20 ? 1.5 : 2.2;
    return (uint8_t)(10 * transmissions * weak + 0.5); /* at most 10 * 11.2 * 2.2 = 246 */
}

static void check_links(void)
{
    for (int i = 1; i < MAX_STATIONS; i++) {
        uint8_t new_cost = link_cost(&neighbours[i]);
        if ((new_cost == 0) != (cost[me][i] == 0))
            links_changed = true; /* a new or a lost neighbour is news for everybody */
        cost[me][i] = new_cost;
        if (i != me && map_time[i] > 0 && now() - map_time[i] > FORGET)
            memset(cost[i], 0, MAX_STATIONS);
    }
}

static void send_links(void)
{
    uint8_t packet[MAX_PACKET] = {'L', (uint8_t)me, (uint8_t)me};
    size_t length = 7;
    put_number(packet + 3, ++map_number[me]);
    for (int i = 1; i < MAX_STATIONS; i++)
        if (cost[me][i] > 0) {
            packet[length++] = (uint8_t)i;
            packet[length++] = cost[me][i];
        }
    transmit_sealed(packet, length);
    links_changed = false;
}

static void read_hello(const uint8_t *packet, size_t length, int sender)
{
    Neighbour *n = &neighbours[sender];
    n->heard = now();
    n->hello = true;
    n->to_him = 0;
    for (size_t i = 2; i + 1 < length; i += 2)
        if (packet[i] == me)
            n->to_him = packet[i + 1];
}

static void read_links(uint8_t *packet, size_t length)
{
    int origin = length >= 7 ? packet[2] : 0;
    if (origin == 0 || origin >= MAX_STATIONS || origin == me)
        return;
    uint32_t number = get_number(packet + 3);
    if (number <= map_number[origin])
        return; /* old news */
    map_number[origin] = number;
    map_time[origin] = now();
    memset(cost[origin], 0, MAX_STATIONS);
    for (size_t i = 7; i + 1 < length; i += 2)
        if (packet[i] > 0 && packet[i] < MAX_STATIONS)
            cost[origin][packet[i]] = packet[i + 1];
    packet[1] = (uint8_t)me; /* pass it on, once */
    transmit_sealed(packet, length);
}

/* ---------- messages ---------- */

static void send_event(char what, const Message *m)
{
    uint8_t packet[MAX_PACKET] = {'E', (uint8_t)me, (uint8_t)what};
    put_number(packet + 3, m->id);
    packet[7] = m->from;
    packet[8] = m->hops;
    memcpy(packet + 9, m->way, m->hops);
    size_t text = strlen(m->text);
    memcpy(packet + 9 + m->hops, m->text, text);
    transmit(packet, 9 + m->hops + text);
}

static bool was_seen(const Message *m)
{
    for (int i = 0; i < SEEN; i++)
        if (seen[i].id == m->id && seen[i].receipt == m->receipt && seen[i].attempt == m->attempt &&
            seen[i].hops == m->hops)
            return true;
    seen[seen_next] = (Seen){m->id, m->receipt, m->attempt, m->hops};
    seen_next = (seen_next + 1) % SEEN;
    return false;
}

/* Finds a free place. A full station gives up its least important message for a more important one. */
static bool add_to_queue(const Message *m)
{
    Message *place = NULL;
    for (int i = 0; i < QUEUE; i++) {
        if (!queue[i].used) {
            place = &queue[i];
            break;
        }
        if (queue[i].from != me && queue[i].priority > m->priority && (!place || queue[i].priority > place->priority))
            place = &queue[i];
    }
    if (!place)
        return false;
    *place = *m;
    place->used = true;
    place->time = now();
    place->next_try = 0;
    place->next = place->tries = 0;
    place->sent = false;
    return true;
}

static void message_arrived(const Message *m)
{
    if (m->receipt) {
        for (int i = 0; i < QUEUE; i++)
            if (queue[i].used && queue[i].id == m->id && queue[i].from == me && !queue[i].receipt) {
                queue[i].used = false; /* done, the first station can forget it */
                send_event('R', m);
            }
        return;
    }
    bool known = false;
    for (int i = 0; i < SEEN; i++)
        known = known || arrived[i] == m->id;
    if (!known) {
        arrived[arrived_next] = m->id;
        arrived_next = (arrived_next + 1) % SEEN;
        send_event('D', m);
    }
    Message receipt = {.id = m->id, .from = (uint8_t)me, .to = m->from, .receipt = true, .attempt = m->attempt};
    add_to_queue(&receipt); /* priority 0: before everything else */
}

static void read_message(const uint8_t *packet, size_t length)
{
    if (length < MESSAGE_HEAD + MAX_HOPS || packet[2] != me)
        return; /* the radio brings everything, but this is for somebody else */
    Message m = {.id = get_number(packet + 3), .from = packet[7], .to = packet[8], .priority = packet[9],
                 .receipt = packet[10] != 0, .attempt = packet[11], .hops = packet[12]};
    if (m.hops >= MAX_HOPS || m.from == 0 || m.from >= MAX_STATIONS || m.to == 0 || m.to >= MAX_STATIONS)
        return;
    memcpy(m.way, packet + MESSAGE_HEAD, m.hops);
    size_t text = length - MESSAGE_HEAD - MAX_HOPS;
    memcpy(m.text, packet + MESSAGE_HEAD + MAX_HOPS, text < MAX_TEXT ? text : MAX_TEXT);

    uint8_t answer[10 + SEAL_SIZE] = {'G', (uint8_t)me, packet[1]};
    put_number(answer + 3, m.id);
    answer[7] = m.receipt;
    answer[8] = m.attempt;
    answer[9] = m.hops;

    bool again = was_seen(&m); /* my GOT IT was lost, so he sent it a second time */
    m.way[m.hops++] = packet[1];
    if (!again) {
        if (m.to == me)
            message_arrived(&m);
        else if (!add_to_queue(&m))
            return; /* no place: no answer, so the message stays with the station before */
    }
    transmit_sealed(answer, 10);
}

static void read_got_it(const uint8_t *packet, size_t length)
{
    if (length < 10 || packet[2] != me)
        return;
    uint32_t id = get_number(packet + 3);
    for (int i = 0; i < QUEUE; i++) {
        Message *m = &queue[i];
        if (!m->used || m->id != id || m->receipt != packet[7] || m->attempt != packet[8] || m->hops != packet[9])
            continue;
        if (m->from == me && !m->receipt) { /* keep it until the receipt is back */
            m->sent = true;
            m->next_try = now() + RECEIPT_TIME;
        } else {
            m->used = false;
        }
    }
}

static void read_write(const uint8_t *packet, size_t length)
{
    if (length < 8 || packet[1] != 0 || packet[6] == 0 || packet[6] >= MAX_STATIONS)
        return;
    Message m = {.id = get_number(packet + 2), .from = (uint8_t)me, .to = packet[6], .priority = packet[7]};
    size_t text = length - 8;
    memcpy(m.text, packet + 8, text < MAX_TEXT ? text : MAX_TEXT);
    if (m.to == me)
        message_arrived(&m);
    else
        add_to_queue(&m);
}

/* Sends one message: the most important one, and the oldest when two are equal. */
static void send_next_message(void)
{
    Message *best = NULL;
    for (int i = 0; i < QUEUE; i++) {
        Message *m = &queue[i];
        if (!m->used || m->next_try > now() || routes.next[m->to] == 0)
            continue; /* no way to the station: keep the message until there is one */
        if (!best || m->priority < best->priority || (m->priority == best->priority && m->time < best->time))
            best = m;
    }
    if (!best)
        return;
    if (best->sent) { /* the receipt did not come back in time */
        best->sent = false;
        best->attempt++;
        best->tries = 0;
    }
    uint8_t next = routes.next[best->to];
    if (next != best->next) {
        best->next = next;
        best->tries = 0;
    }
    if (++best->tries > TRIES) { /* he does not answer: do not wait for the missing hello */
        best->tries = 0;
        if (!fixed)
            neighbours[next] = (Neighbour){0};
        return;
    }
    uint8_t packet[MAX_PACKET] = {'M', (uint8_t)me, next};
    put_number(packet + 3, best->id);
    packet[7] = best->from;
    packet[8] = best->to;
    packet[9] = best->priority;
    packet[10] = best->receipt;
    packet[11] = best->attempt;
    packet[12] = best->hops;
    memcpy(packet + MESSAGE_HEAD, best->way, best->hops);
    size_t text = strlen(best->text);
    memcpy(packet + MESSAGE_HEAD + MAX_HOPS, best->text, text);
    transmit_sealed(packet, MESSAGE_HEAD + MAX_HOPS + text);
    best->next_try = now() + ANSWER_TIME;
}

/* ---------- the application and the main loop ---------- */

static void send_state(void)
{
    uint8_t packet[MAX_PACKET] = {'S', (uint8_t)me, 0};
    for (int i = 0; i < QUEUE; i++)
        packet[2] = (uint8_t)(packet[2] + (queue[i].used && !queue[i].sent));
    size_t length = 3;
    for (int i = 1; i < MAX_STATIONS; i++) {
        packet[length++] = routes.next[i];
        packet[length++] = (uint8_t)(routes.cost[i] < 250 ? routes.cost[i] : 250);
        packet[length++] = cost[me][i];
    }
    transmit(packet, length);
}

static void read_packet(void)
{
    uint8_t packet[MAX_PACKET];
    ssize_t length = recv(radio, packet, sizeof packet, 0);
    if (length < 2 || packet[1] == me || packet[1] >= MAX_STATIONS)
        return;
    if (packet[1] == 0) { /* the application at this station, it has a cable and needs no seal */
        if (packet[0] == 'W')
            read_write(packet, (size_t)length);
        if (packet[0] == 'B' && length >= 3)
            battery = packet[2];
        return;
    }
    length = (ssize_t)check_seal(packet, (size_t)length);
    if (length < 2)
        return;
    switch (packet[0]) {
    case 'H': read_hello(packet, (size_t)length, packet[1]); break;
    case 'L': read_links(packet, (size_t)length); break;
    case 'M': read_message(packet, (size_t)length); break;
    case 'G': read_got_it(packet, (size_t)length); break;
    }
}

int main(int count, char **words)
{
    int port = count >= 3 ? atoi(words[2]) : 0;
    me = count >= 3 ? atoi(words[1]) : 0;
    fixed = count >= 4 && strcmp(words[3], "fixed") == 0;
    const char *secret = getenv("MESH_KEY");
    if (!secret || !read_key(secret, key)) {
        fprintf(stderr, "station: MESH_KEY needs 32 hexadecimal digits\n");
        return 1;
    }
    if (me < 1 || me >= MAX_STATIONS || port < 1 || port > 65535) {
        fprintf(stderr, "usage: station <number 1-31> <port of the radio> [fixed]\n");
        return 1;
    }

    struct sockaddr_in address = {.sin_family = AF_INET, .sin_port = htons((uint16_t)port)};
    address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    radio = socket(AF_INET, SOCK_DGRAM, 0);
    if (radio < 0 || connect(radio, (struct sockaddr *)&address, sizeof address) < 0) {
        perror("radio");
        return 1;
    }

    started = now();
    map_number[me] = (uint32_t)time(NULL); /* after a restart the numbers must not be older than before */
    /* 16 packets per second of real time, so the counter never goes back after a restart either */
    my_counter = (uint32_t)((uint64_t)(time(NULL) - 1767225600) * 16 & 0xffffffff);
    double hello = started + me * HELLO_TIME / MAX_STATIONS, links = started + LINKS_TIME, state = 0;
    struct pollfd wait = {.fd = radio, .events = POLLIN};
    double tick = 0;

    for (;;) {
        if (poll(&wait, 1, 50) > 0)
            read_packet();
        double time = now();
        if (time < tick)
            continue;
        tick = time + 0.05;

        if (time >= hello) {
            send_hello();
            hello = time + HELLO_TIME;
        }
        if (!fixed || time - started < FIXED_AFTER) {
            Routes before = routes;
            check_links();
            find_routes(cost, me, &routes);
            if (memcmp(before.next, routes.next, sizeof routes.next) != 0)
                state = 0; /* the application wants to see new ways at once */
        }
        if (links_changed || time >= links) {
            send_links();
            links = time + LINKS_TIME;
        }
        if (time >= state) {
            send_state();
            state = time + HELLO_TIME;
        }
        send_next_message();
    }
}
