/* SipHash-2-4: a signature for short messages (Aumasson and Bernstein, 2012).
 *
 * Only somebody with the key can calculate it, and it needs just additions, rotations and XOR, so it is fast on
 * the small processor of a radio station. The names are the same as in the paper. */
#include "seal.h"

#define ROTATE(x, b) (((x) << (b)) | ((x) >> (64 - (b))))

typedef struct {
    uint64_t v0, v1, v2, v3;
} State;

static void mix(State *s, int rounds)
{
    while (rounds-- > 0) {
        s->v0 += s->v1; s->v1 = ROTATE(s->v1, 13); s->v1 ^= s->v0; s->v0 = ROTATE(s->v0, 32);
        s->v2 += s->v3; s->v3 = ROTATE(s->v3, 16); s->v3 ^= s->v2;
        s->v0 += s->v3; s->v3 = ROTATE(s->v3, 21); s->v3 ^= s->v0;
        s->v2 += s->v1; s->v1 = ROTATE(s->v1, 17); s->v1 ^= s->v2; s->v2 = ROTATE(s->v2, 32);
    }
}

static uint64_t read_number(const uint8_t *bytes, size_t length)
{
    uint64_t number = 0;
    for (size_t i = 0; i < length; i++)
        number |= (uint64_t)bytes[i] << (8 * i);
    return number;
}

uint64_t siphash(const uint8_t *data, size_t length, const uint8_t key[KEY_SIZE])
{
    uint64_t k0 = read_number(key, 8), k1 = read_number(key + 8, 8);
    State s = {k0 ^ 0x736f6d6570736575u, k1 ^ 0x646f72616e646f6du, k0 ^ 0x6c7967656e657261u, k1 ^ 0x7465646279746573u};
    size_t rest = length % 8;
    for (size_t i = 0; i + 8 <= length; i += 8) {
        uint64_t part = read_number(data + i, 8);
        s.v3 ^= part;
        mix(&s, 2);
        s.v0 ^= part;
    }
    uint64_t last = (uint64_t)(length & 0xff) << 56 | read_number(data + length - rest, rest);
    s.v3 ^= last;
    mix(&s, 2);
    s.v0 ^= last;
    s.v2 ^= 0xff;
    mix(&s, 4);
    return s.v0 ^ s.v1 ^ s.v2 ^ s.v3;
}

int read_key(const char *text, uint8_t key[KEY_SIZE])
{
    for (int i = 0; i < 2 * KEY_SIZE; i++) {
        char c = text[i];
        int digit = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1;
        if (digit < 0)
            return 0;
        key[i / 2] = (uint8_t)(i % 2 ? key[i / 2] | digit : digit << 4);
    }
    return text[2 * KEY_SIZE] == '\0';
}
