"""Reviewer adapter. Only the manual synthetic path is reachable here."""
from hashlib import sha256
from pathlib import Path

from asof import manual, pair, quality
from asof.domain import require
from p5lab.corpus import decode
from p5lab.matching import canonical, digest, exact

CASES = Path(__file__).resolve().parent / "episodes"
# Independent file commitments. Compare only when the stage is actually read.
PINS = {
    "plan": "aea5b05ce72aced83f303d14b42c134b026d0900d05699389034f31ed4bd115e",
    "context": "90be56175614807e5e7b0a9687c54ae6eae499ddf2d9d16c33727cbb72a5179b",
    "close": "38ef31d90bc8a36a5e0f624a347b1f5a0674eedd3c00ec1d8ed0dbfad25e127c",
}
TERMS = ("units", "cap", "risk", "fee")
CHOICE = ("reading", "action", "confidence", "reason", "basis")


def fields(obj, names):
    exact(obj, names, names)


def packed(obj):
    return (canonical(obj) + "\n").encode("utf-8")


def open_file(path):
    require(path.is_file() and not path.is_symlink())
    with path.open("rb") as f:
        return f.read(65537)


def same(left, right):
    # JSON booleans must not compare equal to integer values.
    require(canonical(left) == canonical(right), "STALE")


def blank_answer():
    return dict(reading="", action="", confidence="", reason="", basis=[])


def decision(view, proposal, units, stage, source, first=None):
    """Bind the risk call in the t12 operation. Use logical stamps, never wall time."""
    fields(proposal, CHOICE if stage == 1 else (*CHOICE, "risk_call"))
    if stage == 2:
        require(proposal["risk_call"] in ("within", "over"), "RISK_CALL_REQUIRED")
    answer = {k: proposal[k] for k in CHOICE}
    answer["units"] = units if answer["action"] == "act" else 0
    parsed = pair.answer(answer, view)
    operation = digest(["review/1", stage, source, view["seal"], units, proposal])[:32]
    episode = first["episode"] if first else digest(["pair", operation])
    prep = dict(variant="M", actor="curator", episode=episode, operation=operation,
                stage=stage, view=view, answer=parsed)
    return pair.decision(prep, str(10 + stage))


class Desk:
    def __init__(self, folder=CASES, pins=PINS):
        self.folder = folder
        self.pins = dict(pins)

    def read(self, name):
        data = open_file(self.folder / (name + ".json"))
        require(sha256(data).hexdigest() == self.pins[name], "INCOMPATIBLE_STAGE")
        return decode(data)

    def plans(self):
        return self.read("plan")

    def source_id(self, base):
        return digest(base)

    def opening(self, case):
        rows = self.plans()
        require(type(case) is str and case in rows, "CASE")
        base = rows[case]
        fields(base, manual.OPEN | {"revision", "units"})
        require(base["label"] == case and type(base["revision"]) is int and base["revision"] > 0)
        manual.bounded(base["units"], 1, 12)
        manual.source({k: base[k] for k in manual.OPEN})
        return base

    def template(self, case):
        base = self.opening(case)
        return dict(case=case, source=self.source_id(base), terms={k: base[k] for k in TERMS},
                    intent=blank_answer(), decision=dict(blank_answer(), risk_call=""))

    def plan(self, request):
        fields(request, ("case", "source", "terms"))
        base = self.opening(request["case"])
        require(request["source"] == self.source_id(base), "STALE_PLAN")
        terms = request["terms"]
        fields(terms, TERMS)
        manual.bounded(terms["units"], 1, 12)
        data = {k: terms[k] if k in terms else base[k] for k in manual.OPEN}
        return pair.project(manual.source(data))

    def evidence(self, name, request, keys):
        case = request["case"]
        base = self.opening(case)
        require(request["source"] == self.source_id(base), "STALE_PLAN")
        rows = self.read(name)
        require(case in rows, "MISSING_STAGE")
        row = rows[case]
        fields(row, {"label", "revision", "entry"} | set(keys))
        same([row["label"], row["revision"], row["entry"]],
             [case, base["revision"], base["p11"]])
        return row

    def context(self, request):
        c = self.evidence("context", request, ("event", "known", "c3"))
        same([c["event"], c["known"]], [11, 12])
        return c["c3"]

    def intent(self, request, choice, *, prior=None):
        view = self.plan(request)
        first = decision(view, choice, request["terms"]["units"], 1, request["source"])
        initial = pair.report(None, first, None, 11)
        if prior is not None:
            same(initial, prior["initial"])
        # Do not open context until the original first decision is valid.
        src = manual.source({"c3": self.context(request)}, first)
        return dict(plan=request, intent=choice, initial=initial, view=pair.project(src, first))

    def lock(self, pending, choice):
        bound = self.intent(pending["plan"], pending["intent"], prior=pending)
        same(bound, pending)
        first = bound["initial"]["first"]
        units = bound["plan"]["terms"]["units"]
        second = decision(bound["view"], choice, units, 2, bound["plan"]["source"], first)
        require(int(first["locked_ns"]) < int(second["locked_ns"]), "CHRONOLOGY")
        pre = quality.brief(pair.report(None, first, second, 12))
        require(pre["result"]["net"] is None and not pre["report"]["known_path"])
        request = dict(bound["plan"], intent=bound["intent"], decision=choice)
        return dict(schema="review/1", request=request, initial=bound["initial"], pre=pre)

    def prepare(self, request, *, prior=None):
        fields(request, ("case", "source", "terms", "intent", "decision"))
        plan = {k: request[k] for k in ("case", "source", "terms")}
        return self.lock(self.intent(plan, request["intent"], prior=prior), request["decision"])

    def closing(self, locked):
        data = self.evidence("close", locked["request"], ("marks", "receipt"))
        marks = data["marks"]
        require(type(marks) is list and len(marks) == 4, "CHRONOLOGY")
        for tick, row in enumerate(marks, 13):
            require(type(row) is list and len(row) == 3, "CHRONOLOGY")
            same(row[:2], [tick, tick])
        receipt = data["receipt"]
        fill = None
        if receipt is not None:
            require(type(receipt) is list and len(receipt) == 3, "RECEIPT")
            same(receipt[:2], [16, 16])
            fill = manual.bounded(receipt[2])
        return dict(late=None, marks=[row[2] for row in marks], fill=fill), {}

    def reveal(self, locked):
        fresh = self.prepare(locked["request"], prior=locked)
        same(fresh, locked)
        pre = fresh["pre"]
        first, second = pre["report"]["first"], pre["report"]["second"]
        ending, provenance = self.closing(fresh)
        if second["answer"]["action"] != "act":
            ending["fill"] = None
        ending = manual.ending(ending, second)
        final = quality.brief(pair.report(None, first, second, 16, ending))
        same(final["entry"], pre["entry"])
        same(first, fresh["initial"]["first"])
        return dict(fresh, final=final, **provenance)

    def replay(self, raw):
        record = decode(raw)
        rebuilt = self.reveal(self.prepare(record["request"]))
        require(packed(rebuilt) == raw, "INCOMPATIBLE_REPLAY")
        return rebuilt
