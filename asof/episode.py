# PoC-5 | Exact declarations, reduced module. See SOURCE.md.
from fractions import Fraction
from p5lab.matching import exact
from p5lab.corpus import decode
from .domain import require


def visible(source, as_of):
    return [dict(r) for r in source["observations"] if r["event"] <= as_of and r["known"] <= as_of]


def geometry(rows):
    frames = []
    for name in ("fast", "slow", "context"):
        points = sorted((r for r in rows if r["frame"] == name), key=lambda r: r["event"])
        item = dict(frame=name, count=len(points), ids=[r["id"] for r in points],
                    whole_speed=None, recent_speed=None, first_speed=None, shape="missing")
        if len(points) == 3:
            a, b, c = points
            first = Fraction(b["value"]-a["value"], b["event"]-a["event"])
            recent = Fraction(c["value"]-b["value"], c["event"]-b["event"])
            whole = Fraction(c["value"]-a["value"], c["event"]-a["event"])
            shape = "rising" if first > 0 and recent > 0 else "falling" if first < 0 and recent < 0 else "turning"
            item.update(first_speed=str(first), recent_speed=str(recent), whole_speed=str(whole), shape=shape)
        frames.append(item)
    if any(f["shape"] == "missing" for f in frames):
        status, reason = "INSUFFICIENT", "Konteks wajib belum lengkap pada waktu keputusan."
    elif any(Fraction(f["whole_speed"]) < 0 and Fraction(f["recent_speed"]) < 0 for f in frames):
        status, reason = "CONFLICT", "Ada arah konteks yang berlawanan dengan kandidat long."
    elif any(f["shape"] != "rising" for f in frames):
        status, reason = "AMBIGUOUS", "Arah keseluruhan dan gerak terakhir tidak cukup selaras; tinjau perubahan bentuk."
    else:
        status, reason = "ALIGNED", "Bentuk primer naik dan konteks yang tersedia searah. Ini belum membuktikan kualitas sinyal."
    return dict(frames=frames, status=status, reason=reason,
                method="Geometri deterministik pada titik sintetis. Bukan pengenalan piksel, probabilitas atau tafsiran ahli.")


def answer(raw, view):
    a = decode(raw.encode(), 4096) if type(raw) is str else raw
    fields = {"reading", "action", "units", "confidence", "reason", "basis"}
    require(type(a) is dict)
    exact(a, fields, fields)
    require(a["reading"] in ("candidate", "weak", "conflict", "insufficient")
            and a["action"] in ("act", "pass", "abstain")
            and a["confidence"] in ("low", "medium", "high"))
    require(type(a["units"]) is int and 0 <= a["units"] <= 12)
    require((a["action"] == "act" and a["units"] >= 1) or (a["action"] != "act" and a["units"] == 0))
    require(type(a["reason"]) is str and 8 <= len(a["reason"].strip()) <= 600
            and len(a["reason"]) <= 600 and a["reason"].isprintable())
    require(type(a["basis"]) is list and 1 <= len(a["basis"]) <= 9
            and all(type(x) is str for x in a["basis"]) and len(set(a["basis"])) == len(a["basis"]))
    require(set(a["basis"]) <= {r["id"] for r in view["observations"]}, "STALE")
    return dict(a, reason=a["reason"].strip(), basis=sorted(a["basis"]))


def process(view, a):
    g = geometry(view["observations"])["status"]
    if a["action"] == "act":
        choice = "WITHIN_DECLARED_CONSTRAINT" if g == "ALIGNED" else "UNSUPPORTED_ACTION" if g == "INSUFFICIENT" else "CONSTRAINT_DEVIATION"
    elif a["action"] == "abstain":
        choice = "SUPPORTED_ABSTENTION" if g == "INSUFFICIENT" else "ABSTAIN_RECORDED"
    else:
        choice = {"CONFLICT":"SUPPORTED_CONFLICT_PASS", "INSUFFICIENT":"PASS_WITH_MISSING_EVIDENCE",
                  "AMBIGUOUS":"CAUTION_PASS", "ALIGNED":"DISCRETIONARY_PASS"}[g]
    expected = {"ALIGNED": "candidate", "CONFLICT": "conflict", "INSUFFICIENT": "insufficient", "AMBIGUOUS": "weak"}[g]
    return dict(eligibility=g, action_review=choice,
                size_review="NOT_APPLICABLE" if a["action"] != "act" else "CAP_BREACH" if a["units"] > view["plan"]["size_cap"] else "WITHIN_CAP",
                reading_relation="AGREES_WITH_GEOMETRY" if a["reading"] == expected else "DIFFERS_FROM_GEOMETRY",
                cited_frames=sorted({r["frame"] for r in view["observations"] if r["id"] in a["basis"]}),
                expert_quality="UNKNOWN", rare_probability="UNKNOWN",
                note="Kesesuaian dengan geometri contoh bukan penilaian ahli. Hasil kemudian tidak menulis ulang penilaian proses ini.")
