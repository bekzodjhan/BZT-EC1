"""AI / quantization module — declared, not implemented.

QDI (quantized-deep-inference) experiments from `bekzodjhan/Bekzodjon-BZT-X-QDI` are not in
this repository. The entry is a placeholder with the acceptance condition written down, so the
gap is visible.

Acceptance condition before anything is accepted here: a real model, a real task, and measured
quality / memory / throughput / kernel cost against INT8, INT4, FP16 and BF16 baselines. The
measured evidence so far (BZT-CE32 v1.4, `docs/RESULTS.md` §5) says a 21-bit-significand
adaptive format is *worse* than binary32 for matmul and MLP, so a negative result is the
expected outcome and must be published as such.
"""
from core import declare_unavailable

MODULE = "ai"

for _name, _reason in (
    ("qdi", "not ported: needs a real model, a task metric and INT8/FP16 baselines"),
    ("kv-cache", "not implemented: no kernel, no measurement"),
):
    declare_unavailable(_name, MODULE, _reason)

__all__ = ["MODULE"]
