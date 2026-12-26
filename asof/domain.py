# PoC-5 | Exact declarations, reduced module. See SOURCE.md.
from p5lab.matching import fail


def require(condition, code="INVALID_INPUT"):
    if not condition:
        fail(code, "Request outside this profile.")
