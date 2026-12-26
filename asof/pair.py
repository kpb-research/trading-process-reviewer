# PoC-5 | Exact declarations, reduced module. See SOURCE.md.
import re
from p5lab.matching import digest
from . import episode, manual
from .domain import require


def sealed(body):
    return dict(body, seal=digest(body))


def project(source, first=None):
    cutoff = 12 if first else 11
    observed = episode.visible(source, cutoff)
    prior = first["view"]["observations"] if first else []
    extra = {}
    rule = "Tindakan long memerlukan konteks lengkap dan searah. Ukuran maksimum empat unit."
    if source["version"] == manual.VERSION:
        extra = {"input":source["input"], "origin":"MANUAL_SYNTHETIC"}
        rule = f'Long memerlukan konteks lengkap dan searah. Batas {source["plan"]["size_cap"]} unit.'
    return sealed(dict(**extra, schema="PairView/1", source=source["episode"], as_of=cutoff,
                       parent=first["seal"] if first else "", observations=observed,
                       added=[r for r in observed if first and r not in prior],
                       plan=source["plan"], unit="sen SYN / indeks terpisah",
                       rule=rule,
                       clock="Kunci pertama mencatat niat. Hanya keputusan t12 dapat menghasilkan simulasi."))


def answer(raw, view):
    require(type(raw) is dict)
    waiting = raw.get("action") == "wait"
    check = dict(raw, action="pass") if waiting else raw
    parsed = episode.answer(check, view)
    if waiting:
        parsed["action"] = "wait"
    return parsed


def assessment(view, a):
    result = episode.process(view, a)
    if a["action"] == "wait":
        result["action_review"] = "WAIT_RECORDED"
    return dict(result, reason_quality="UNASSESSED", model="NOT_RUN", expert_reference="UNKNOWN")


def decision(prep, stamp):
    require(type(stamp) is str and re.fullmatch("[0-9]{1,24}", stamp), "CORRUPT")
    return sealed(dict(schema="PairDecision/1", episode=prep["episode"], variant=prep["variant"],
                       stage=prep["stage"], actor=prep["actor"], operation=prep["operation"],
                       locked_ns=stamp, parent=prep["view"]["parent"], view=prep["view"],
                       answer=prep["answer"], process=assessment(prep["view"], prep["answer"])))


def report(source, first, second, as_of, ending=None):
    require(type(as_of) is int and as_of in (11, 12, 13, 14, 15, 16))
    body = dict(schema="PairReport/1", episode=first["episode"], as_of=as_of, first=first,
                scope="Simulasi sintetis. Alasan disimpan tanpa penilaian makna. Tidak ada transaksi.",
                execution_evidence="UNKNOWN", human_review="NOT_RUN", training="NOT_ADMITTED")
    if first["variant"]=="M":
        body.update(schema="ManualPairReport/1", origin="MANUAL_SYNTHETIC")
    if as_of == 11:
        return sealed(body)
    require(second is not None, "LOCK_FIRST")
    require(second["parent"] == first["seal"] and first["episode"] == second["episode"], "CORRUPT")
    a, b = first["answer"], second["answer"]
    results = manual.evaluation(second,as_of,ending) if first["variant"]=="M" else dict(
        late=[r for r in episode.visible(source, as_of) if r["known"] > 12],
        known_path=[r for r in source["tail"] if max(r["event"],r["known"]) <= as_of],
        simulation=episode.simulation(source,b,as_of))
    body.update(**results, second=second, added=second["view"]["added"],
                changes={k: [a[k], b[k]] for k in a if a[k] != b[k]},
                action_changed=a["action"] != b["action"],
                operator_attribution="UNKNOWN", order=None, acknowledgment=None, actual_fill=None)
    return sealed(body)
