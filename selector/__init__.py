"""Selector: pick a format for a workload and say why.

The selector never invents a number. It measures the candidates on the workload it was given
(or on a representative sample), filters them by the caller's requirements, and returns the
choice together with the measurement that justified it. If nothing satisfies the requirements it
returns a **safe fallback** with the violated constraints listed — it never silently returns a
format that breaks a promise.
"""
from .policy import Decision, Requirements, choose, explain

__all__ = ["Decision", "Requirements", "choose", "explain"]
