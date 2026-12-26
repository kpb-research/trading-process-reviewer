# PoC-5 | Exact declarations, reduced module. See SOURCE.md.
from .books import check
from .matching import fail


def object_pairs(pairs):
    d=dict(pairs);check(len(d)==len(pairs),'Repeated property.')
    return d


def unsupported(value):
    fail('INVALID_INPUT','Use whole numbers or explicit null.')
