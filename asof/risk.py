# PoC-5 | Exact declarations, reduced module. See SOURCE.md.


def full_fill(entry, fill, units, fee_per_unit):
    gross = units * (fill - entry)
    return gross, gross - units * fee_per_unit


def sampled_decline(pnl):
    peak = dd = 0
    for value in pnl:
        peak = max(peak, value)
        dd = max(dd, peak-value)
    return dd
