CFLAGS = -std=c11 -D_POSIX_C_SOURCE=200809L -O2 -Wall -Wextra -Wconversion -Werror

PARTS = station.c routes.c seal.c
HEADS = routes.h packets.h seal.h

station: $(PARTS) $(HEADS)
	$(CC) $(CFLAGS) -o $@ $(PARTS)

# With checks for wrong memory access, used by the tests
station-checked: $(PARTS) $(HEADS)
	$(CC) $(CFLAGS) -g -fsanitize=address,undefined -o $@ $(PARTS)

test: test_mesh.c routes.c seal.c $(HEADS)
	$(CC) $(CFLAGS) -fsanitize=address,undefined -o test_mesh test_mesh.c routes.c seal.c
	./test_mesh

clean:
	rm -f station station-checked test_mesh

.PHONY: test clean
