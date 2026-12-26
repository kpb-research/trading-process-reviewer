# PoC-5 | Exact declarations, reduced module. See SOURCE.md.
import json
from .acquire import object_pairs, unsupported
from .books import check
from .matching import fail


def decode(b,limit=65536):
    check(0<len(b)<=limit and not b.startswith(b'\xef\xbb\xbf'),'Check byte bound or UTF-8 BOM.')
    try:
        o=json.loads(b.decode('utf-8'),object_pairs_hook=object_pairs,parse_constant=unsupported,parse_float=unsupported)
        check(type(o) is dict)
        return o
    except (UnicodeError,ValueError,RecursionError):fail('INVALID_INPUT','Use a strict UTF-8 JSON object with unique properties.')
