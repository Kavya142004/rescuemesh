#ifndef SEAL_H
#define SEAL_H

#include <stddef.h>
#include <stdint.h>

#define KEY_SIZE 16
#define SEAL_SIZE 12 /* a counter with 4 bytes and a signature with 8 bytes at the end of each packet */

uint64_t siphash(const uint8_t *data, size_t length, const uint8_t key[KEY_SIZE]);

int read_key(const char *text, uint8_t key[KEY_SIZE]); /* 32 hexadecimal digits, returns 0 when it is wrong */

#endif
