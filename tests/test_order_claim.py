"""A21H's ordering claim, as corrected in v0.14.0.

`spec/a21h14.json` used to say the sort key was "monotone in value over the whole code space
excluding NaN". It is not: the classes cover overlapping value ranges, so codes are grouped by
class and the code order is only the value order *inside* a class. Two canonical counterexamples
are pinned here. The correction changes no decode rule and no code — only the claim.
"""

import modules  # noqa: F401
from core import get

A21H = get("a21h14")

# (lower code, its value, higher code, its value, both_canonical). The first pair is the strong
# evidence: both codes are the canonical encoding of their value. The second pair crosses into a
# non-canonical uniform code, which still counts against "monotone over the whole code space".
COUNTEREXAMPLES = [
    (0x1FFF9C1A, 127.99999999983815, 0x200069AA, 1.516204938399452e-40, True),
    (0x3FDF5BF0, 3.36874922107525e38, 0x4000026B, 0.0001475811004638672, False),
]


def test_cross_class_code_order_is_not_value_order():
    for low_code, low_value, high_code, high_value, _ in COUNTEREXAMPLES:
        assert low_code < high_code
        assert float(A21H.decode(low_code)) == low_value
        assert float(A21H.decode(high_code)) == high_value
        assert high_value < low_value, "the counterexample has to be a real inversion"


def test_the_strong_counterexample_is_two_canonical_codes():
    """0x1FFF9C1A and 0x200069AA are both canonical, so the inversion is not a reserved-code
    artefact."""
    for code in (0x1FFF9C1A, 0x200069AA):
        value = A21H.decode(code)
        assert not isinstance(value, str)
        assert A21H.encode(value) == code, hex(code)


def test_order_is_monotone_within_each_class():
    """Inside one class the code order is the value order — that part of the old claim holds."""
    for cls in (0, 1, 2):
        base = cls << 29
        previous = None
        for payload in range(0, 1 << 22, 7919):
            code = base | payload
            value = A21H.decode(code)
            if isinstance(value, str):
                continue
            if previous is not None:
                assert value >= previous, (cls, hex(code))
            previous = value


def test_spec_states_the_correction():
    import json
    import pathlib

    spec = json.loads((pathlib.Path(__file__).resolve().parents[1] / "spec" / "a21h14.json").read_text())
    assert "WITHIN one class" in spec["order"]["meaning"]
    assert len(spec["order"]["counterexamples"]) == 2
