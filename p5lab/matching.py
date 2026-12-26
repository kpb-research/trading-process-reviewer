# PoC-5 | Exact declarations, reduced module. See SOURCE.md.
import hashlib
import json


class Fault(Exception):
    def __init__(self, code, message):
        super().__init__(message); self.code=code; self.message=message


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def digest(x):
    return hashlib.sha256(canonical(x).encode()).hexdigest()


def fail(code, text):
    raise Fault(code, text)


def exact(obj, allowed, required=()):
    if not isinstance(obj,dict) or set(obj)-set(allowed) or set(required)-set(obj):
        fail('INVALID_INPUT','Object has missing or unsupported fields.')
