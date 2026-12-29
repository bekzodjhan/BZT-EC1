# Native reference path for the A21H format (ported from BZT-CE32 v1.4.0, commit 4c8f8d4).
# The Python implementation stays the source of truth; this library must agree bit for bit,
# which `tests/test_native_parity.py` checks.
CC ?= cc
CFLAGS ?= -O2 -fPIC -Wall -Wextra
LDLIBS ?= -lm

all: libbzt.so selftest

libbzt.so: bzt.c bzt_fast.c bzt.h bzt_fast.h
	$(CC) $(CFLAGS) -shared -o $@ bzt.c bzt_fast.c $(LDLIBS)

selftest: selftest_fast.c bzt.c bzt_fast.c
	$(CC) $(CFLAGS) -o $@ selftest_fast.c bzt.c bzt_fast.c $(LDLIBS)

check: selftest
	./selftest

clean:
	rm -f libbzt.so selftest

.PHONY: all check clean
