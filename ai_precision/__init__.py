"""AI precision: quantizers used as *baselines* for the format question.

Nothing here is a BZT contribution. These are the formats ML actually uses (int8, int4, fp16,
bf16, fp8, fp4), implemented so that A21H can be compared against them on the same data instead
of against binary32 alone. All of them need calibration (`fit`) on the data; A21H does not.
"""
from .quant import FloatQuant, IntQuant, QUANTIZERS, get_quantizer

__all__ = ["FloatQuant", "IntQuant", "QUANTIZERS", "get_quantizer"]
