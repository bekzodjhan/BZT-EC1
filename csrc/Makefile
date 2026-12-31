# Native reference path for the A21H format (ported from BZT-CE32 v1.4.0, commit 4c8f8d4).
# The Python implementation stays the source of truth; this library must agree bit for bit,
# which `tests/test_native_parity.py` checks.
CC ?= cc
CFLAGS ?= -O2 -fPIC -Wall -Wextra
LDLIBS ?= -lm

all: libbzt.so selftest

libbzt.so: bzt.c bzt_fast.c zfamily.c zarith.c bzt.h bzt_fast.h zarith.h
	$(CC) $(CFLAGS) -shared -o $@ bzt.c bzt_fast.c zfamily.c zarith.c $(LDLIBS)

# Arithmetic parity and speed: the C ops against the Python reference, then the timing.
bench_zarith: bench_zarith.c zarith.c bzt.c bzt_fast.c zfamily.c zarith.h
	$(CC) $(CFLAGS) -o $@ bench_zarith.c zarith.c bzt.c bzt_fast.c zfamily.c $(LDLIBS)

selftest: selftest_fast.c bzt.c bzt_fast.c zfamily.c
	$(CC) $(CFLAGS) -o $@ selftest_fast.c bzt.c bzt_fast.c zfamily.c $(LDLIBS)

exhaustive_z: exhaustive_z.c bzt.c bzt_fast.c zfamily.c bzt.h
	$(CC) $(CFLAGS) -o $@ exhaustive_z.c bzt.c bzt_fast.c zfamily.c $(LDLIBS)

bench_z: bench_z.c bzt.c bzt_fast.c zfamily.c bzt.h
	$(CC) $(CFLAGS) -o $@ bench_z.c bzt.c bzt_fast.c zfamily.c $(LDLIBS)

profile_encode: profile_encode.c bzt.c bzt_fast.c bzt.h bzt_fast.h
	$(CC) $(CFLAGS) -o $@ profile_encode.c bzt.c bzt_fast.c $(LDLIBS)

profile: profile_encode
	./profile_encode

check: selftest
	./selftest

# Sanitizer build: the exhaustive sweep walks 2^32 codes through this code, so an out-of-bounds
# read has 4.3e9 chances to happen. `make sanitize` builds an instrumented copy under a different
# name so the ordinary library stays optimised, then runs the fuzz driver over random codes.
ASAN ?= -fsanitize=address,undefined -fno-omit-frame-pointer -g

libbzt_asan.so: bzt.c bzt_fast.c zfamily.c zarith.c bzt.h bzt_fast.h zarith.h
	$(CC) -O1 $(ASAN) -fPIC -shared -o $@ bzt.c bzt_fast.c zfamily.c zarith.c $(LDLIBS)

fuzz_asan: fuzz_decode.c bzt.c bzt_fast.c zfamily.c zarith.c zarith.h
	$(CC) -O1 $(ASAN) -o $@ fuzz_decode.c bzt.c bzt_fast.c zfamily.c zarith.c $(LDLIBS)

sanitize: libbzt_asan.so fuzz_asan
	./fuzz_asan 200000

clean:
	rm -f libbzt.so selftest libbzt_asan.so fuzz_asan profile_encode bench_z exhaustive_z

.PHONY: all check sanitize profile clean
