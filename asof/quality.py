# PoC-5 | Exact declarations, reduced module. See SOURCE.md.
from p5lab.matching import digest
from . import episode


def seal(body):
    return dict(body, seal=digest(body))


def entry(view, answer, process):
    """No tail, fill, late observations or cohort input permitted on this path."""
    p = view["plan"]
    unit = p["risk_cents"] + p["fee_cents"]
    budget = unit * p["size_cap"]
    used = unit * answer["units"] if answer["action"] == "act" else None
    flags = []
    if used is not None and used > budget:
        flags.append("CAP_BREACH")
    if process["action_review"] in ("UNSUPPORTED_ACTION", "CONSTRAINT_DEVIATION"):
        flags.append(process["action_review"])
    if process["reading_relation"] == "DIFFERS_FROM_GEOMETRY":
        flags.append("READING_DIFFERS")
    context = next((x for x in view["observations"] if x["id"] == "C3"), None)
    return dict(at=view["as_of"], flags=flags, unit=unit, budget=budget, used=used,
                excess=None if used is None else max(0, used-budget),
                context=context, cited="C3" in answer["basis"],
                geometry=episode.geometry(view["observations"]), process=process)


def brief(report):
    d = report["second"]
    sim = report["simulation"]
    outcome = sim["outcome"]
    state = ("NO_POSITION" if d["answer"]["action"] != "act" else
             "UNKNOWN" if outcome is None else "SIMULATED")
    return seal(dict(schema="ProcessReview/1", report=report,
                     entry=entry(d["view"], d["answer"], d["process"]),
                     result=dict(state=state, net=outcome["net"] if outcome else None,
                                 observed_at=report["as_of"], real_execution="UNKNOWN")))
