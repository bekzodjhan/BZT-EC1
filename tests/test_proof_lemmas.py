"""The executable half of `proofs/nearest_code.md`: if these fail, the note is wrong.

Lemma 1 (level adjacency) and Lemma 2 (spacing halves) are pure code-index algebra, so they can
be checked exhaustively instead of argued about.
"""

import pytest

import modules  # noqa: F401
from core import get
from fractions import Fraction

A21H = get("a21h14").engine
HULL = A21H.hull


@pytest.mark.parametrize("name", ["a21h14", "a21h14_n9"])
def test_lemma1_levels_are_adjacent_codes(name):
    """The first index of level g is exactly one above the last index of level g + 1."""
    hull = get(name).engine.hull
    s, m2 = hull.hull_s, hull.F - 1 - hull.hull_s
    assert hull.grid == "hull_flt"
    for g in range((1 << s) - 1):
        first_of_g = (s - 1 - g) << m2
        last_of_g1 = ((s - 2 - g) << m2) + (1 << m2) - 1
        assert first_of_g - last_of_g1 == 1, (name, g)
        # and the values agree with the ordering: the deepest point of g+1 is below the
        # first point of g, with nothing in between
        d_first_g = Fraction(1, 1 << (g + 2))
        d_last_g1 = Fraction((1 << m2) + (1 << m2) - 1, 1 << (g + 3 + m2))
        assert d_last_g1 < d_first_g
        assert d_first_g - d_last_g1 == Fraction(1, 1 << (g + 3 + m2))


@pytest.mark.parametrize("name", ["a21h14", "a21h14_n9"])
def test_lemma2_spacing_halves_at_every_boundary(name):
    hull = get(name).engine.hull
    s, m2 = hull.hull_s, hull.F - 1 - hull.hull_s
    for g in range((1 << s) - 1):
        step_g = Fraction(1, 1 << (g + 2 + m2))
        step_g1 = Fraction(1, 1 << (g + 3 + m2))
        assert step_g == 2 * step_g1, (name, g)


def test_lemma1_mirror_preserves_adjacency():
    """u(mirror(j)) == 1 - u(j), so the side mirror maps neighbours to neighbours.

    The one exception is the centre: r = 0 is the exact-integer code and its mirror image would
    need u = 1, which the grid does not contain (the documented deepest-gap clamp).
    """
    K = HULL.F - 1
    assert HULL.u_of_r(0) == 0
    assert HULL.u_of_r((1 << HULL.F) - 1) == 1 - Fraction(1, 1 << 33)
    for j in range(1, 1 << K, 4099):
        left = HULL.u_of_r(j)
        right = HULL.u_of_r((1 << K) + ((1 << K) - 1 - j))
        assert left + right == 1, (j, left, right)
