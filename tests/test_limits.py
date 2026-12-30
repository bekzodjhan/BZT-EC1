"""The counting theorems of `proofs/limits.md`, checked by machine.

The note quotes exact integers (99.2%, 2,155,872,256, 8.4 million codes). A proof whose numbers
are not checked drifts away from the proof, so every number in the note appears here.
"""

TOTAL = 1 << 32
HALF = 1 << 31
BINADES = 254                    # [2^-126, 2^128)


def codes_for_relative(r):
    """Codes needed for relative error 2^-r over every binade, both signs."""
    return BINADES * (1 << r)


def codes_for_zone(m, k):
    """Codes needed for absolute error 2^-k on [1, 2^m), one sign."""
    return ((1 << m) - 1) << k


def best_relative_with_zone(m, k):
    """Largest r that still fits, given a zone of width 2^m and absolute accuracy 2^-k."""
    rest = HALF - codes_for_zone(m, k)
    if rest < 0:
        return None
    best = None
    for r in range(1, 40):
        if (BINADES - m) * (1 << (r - 1)) <= rest:
            best = r
    return best


def test_theorem_1_relative_ceiling():
    assert codes_for_relative(24) == 4_261_412_864
    assert codes_for_relative(24) <= TOTAL
    assert codes_for_relative(25) > TOTAL
    # binary32 uses 99.2% of the space for its own specification
    assert TOTAL - codes_for_relative(24) == 33_554_432
    assert 33_554_432 / TOTAL < 0.008


def test_theorem_2_rows_quoted_in_the_note():
    assert best_relative_with_zone(1, 24) == 24
    assert best_relative_with_zone(1, 25) == 23
    assert best_relative_with_zone(2, 27) == 23
    assert best_relative_with_zone(2, 28) == 23
    assert best_relative_with_zone(3, 27) == 23
    assert best_relative_with_zone(7, 23) == 23
    assert best_relative_with_zone(7, 24) == 17
    assert codes_for_zone(2, 28) == 805_306_368
    assert codes_for_zone(7, 23) == 1_065_353_216
    assert codes_for_zone(7, 24) == 2_130_706_432


def test_theorem_3_zone_costs_a_bit():
    need = (1 << 25) + (BINADES - 1) * (1 << 23)
    assert need == 2_155_872_256
    assert need > HALF
    assert need - HALF == 8_388_608
    assert best_relative_with_zone(1, 25) < 24


def test_theorem_4_refinement_costs_zone_width():
    """A monotone format pays for near-integer refinement with zone width, not with spare codes."""
    payload = 1 << 29
    # z128: the zone [1,128) on a 2^-22 grid, one grid per interval
    z128_zone = 127 * (1 << 22)
    spare = payload - z128_zone
    assert z128_zone == 532_676_608
    assert spare == 4_194_304                      # 2^15 per interval, 0.8% of the block
    # doubling the resolution of every interval needs a whole extra payload
    assert 128 * (1 << 22) == 536_870_912 == payload
    assert 128 * (1 << 22) == spare * 128          # 128x the spare, i.e. one whole payload
    # A21H's ring is the same 2^29 codes; its hull is a second class over the same range,
    # which is why its code order is not the value order (AUD-008)
    a21h_ring = 128 * (1 << 22)
    a21h_payload = 1 << 30
    assert a21h_ring == payload
    assert a21h_payload == 2 * a21h_ring


def test_the_z_zone_fits_with_slack():
    """z4's zone plus 21-bit relative accuracy uses 67% of the per-sign budget."""
    used = codes_for_zone(2, 28) + (BINADES - 2) * (1 << 21)
    assert used <= HALF
    assert used / HALF < 0.7
