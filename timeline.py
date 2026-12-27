"""One reviewer-authored synthetic source, admitted in three independent reads."""
from asof import manual
from asof.domain import require
from desk import Desk, TERMS, blank_answer, fields, open_file, packed, same
from p5lab.corpus import decode
from p5lab.matching import digest

# One underlying price per tick. The native fast and slow frames share P9 and P11.
OPENING = (("C1", 3), ("C2", 7), ("P7", 7), ("P9", 9), ("P10", 10), ("P11", 11))


def point(row, name, event, known):
    """Never project a value onto a different event or knowledge tick."""
    require(type(row) is list and len(row) == 4, "ROW")
    same(row[:3], [name, event, known])
    return manual.bounded(row[3])


def context_doc(request, value):
    row = None if value is None else ["C3", 11, 12, value]
    return dict(label=request["case"], plan=request["source"], c3=row)


def close_header(request, value):
    return dict(label=request["case"], context=digest(context_doc(request, value)))


class Timeline(Desk):
    """Use separately linked files instead of the packaged case catalog."""
    def __init__(self, folder):
        require(folder.is_dir() and not folder.is_symlink(), "SOURCE_DIRECTORY")
        self.folder = folder

    def read(self, name):
        require(name in ("plan", "context", "close"))
        return decode(open_file(self.folder / (name + ".json")))

    def plans(self):
        doc = self.read("plan")
        fields(doc, ("schema", "label", "revision", "terms", "rows"))
        require(doc["schema"] == "synthetic/1" and type(doc["label"]) is str)
        fields(doc["terms"], TERMS)
        rows = doc["rows"]
        require(type(rows) is list and len(rows) == len(OPENING), "ROW_COUNT")
        points = {name.lower(): point(row, name, tick, tick)
                  for row, (name, tick) in zip(rows, OPENING)}
        base = dict(label=doc["label"], revision=doc["revision"], **doc["terms"], **points)
        return {base["label"]: base}

    def source_id(self, base):
        # Include the format in the identity, even for a label shared with a packaged case.
        return digest(dict(schema="synthetic/1", label=base["label"], revision=base["revision"],
                           terms={k: base[k] for k in TERMS},
                           rows=[[k, t, t, base[k.lower()]] for k, t in OPENING]))

    def context(self, request):
        doc = self.read("context")
        fields(doc, ("label", "plan", "c3"))
        value = None if doc["c3"] is None else point(doc["c3"], "C3", 11, 12)
        same(doc, context_doc(request, value))
        return value

    def closing(self, locked):
        current = locked["pre"]["report"]["second"]["view"]["input"]["c3"]
        doc = self.read("close")
        fields(doc, ("label", "context", "late", "marks", "receipt"))
        same({k: doc[k] for k in ("label", "context")}, close_header(locked["request"], current))
        late = doc["late"]
        if late is not None:
            require(current is None, "DUPLICATE_CONTEXT")
            late = point(late, "C3", 11, 13)
        rows = doc["marks"]
        require(type(rows) is list and len(rows) == 4, "ROW_COUNT")
        marks = [point(row, f"M{t}", t, t) for t, row in enumerate(rows, 13)]
        receipt = doc["receipt"]
        fill = None if receipt is None else point(receipt, "FILL", 16, 16)
        # Bind even an unused quote or fill, without putting its hash into the entry lock.
        return dict(late=late, marks=marks, fill=fill), {"close_source": digest(doc)}

    def draft(self, kind):
        """Source authors can generate linked input forms without computing hashes."""
        case = next(iter(self.plans()))
        req = self.template(case)
        plan = {k: req[k] for k in ("case", "source", "terms")}
        if kind == "context":
            return context_doc(plan, None)
        if kind == "close":
            header = close_header(plan, self.context(plan))
            return dict(header, late=None, marks=[[f"M{t}", t, t, None] for t in range(13, 17)],
                        receipt=None)
        require(kind == "request")
        return dict(schema="intent/1", plan=plan, observations=self.plan(plan)["observations"],
                    intent=req["intent"])

    def decision_form(self, plan, intent, *, prior=None):
        pending = self.intent(plan, intent, prior=prior)
        return dict(schema="decision/1", pending=pending, decision=dict(blank_answer(), risk_call=""))

    def advance(self, record):
        """Accept one editable step. A valid entry lock is the only way to reveal."""
        if record["schema"] == "intent/1":
            fields(record, ("schema", "plan", "observations", "intent"))
            same(self.plan(record["plan"])["observations"], record["observations"])
            return self.decision_form(record["plan"], record["intent"])
        if record["schema"] == "decision/1":
            fields(record, ("schema", "pending", "decision"))
            return self.lock(record["pending"], record["decision"])
        require(record["schema"] == "review/1")
        return self.reveal(record)

    def replay(self, raw):
        """Rebuild the exact saved stage, never advancing to a later one."""
        record = decode(raw)
        if record["schema"] == "intent/1":
            rebuilt = self.draft("request")
        elif record["schema"] == "decision/1":
            p = record["pending"]
            rebuilt = self.decision_form(p["plan"], p["intent"], prior=p)
        else:
            require(record["schema"] == "review/1")
            rebuilt = self.prepare(record["request"], prior=record)
            if "final" in record:
                fields(record, (*rebuilt, "final", "close_source"))
                same({k: record[k] for k in rebuilt}, rebuilt)
                rebuilt = self.reveal(rebuilt)
        require(packed(rebuilt) == raw, "INCOMPATIBLE_REPLAY")
        return rebuilt
