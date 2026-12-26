# PoC-5 | Exact declarations, reduced module. See SOURCE.md.
from .matching import fail


def check(ok,msg='Invalid book field or term.'):
    if not ok:fail('INVALID_INPUT',msg)
