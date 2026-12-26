"""Offline acceptance checks. All episodes and expected values here are fictional."""
import copy
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from desk import Desk, CASES, PINS, decode, packed
from p5lab.matching import Fault
from review import Run
from pages import page


def request(desk, case="Rill", call="within"):
    data = desk.template(case)
    data["intent"] = dict(action="wait", reading="insufficient", confidence="low",
                          reason="Wait for the third context observation.", basis=["C2"])
    data["decision"] = dict(action="act", reading="candidate", confidence="medium",
                            reason="All three series rise at both intervals.", basis=["C3"],
                            risk_call=call)
    return data


def play(desk, data):
    return desk.reveal(desk.prepare(data))


def fixture_pins(folder):
    return {k: sha256((folder / (k + ".json")).read_bytes()).hexdigest() for k in PINS}


def larch(folder):
    """Fresh comparison. No application code names this episode."""
    plan = dict(label="Larch", revision=7, p7=1545, p9=1563, p10=1578, p11=1590,
                c1=706, c2=717, risk=38, fee=2, units=8, cap=8)
    context = dict(label="Larch", revision=7, entry=1590, event=11, known=12, c3=722)
    close = dict(label="Larch", revision=7, entry=1590,
                 marks=[[13,13,1594], [14,14,1572], [15,15,1604], [16,16,1623]],
                 receipt=[16,16,1617])
    for name, row in (("plan", plan), ("context", context), ("close", close)):
        (folder / (name + ".json")).write_bytes(packed({"Larch": row}))
    return Desk(folder, fixture_pins(folder))


class Review(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.desk = Desk(shutil.copytree(CASES, self.folder / "episodes"))

    def change(self, name, key, row, case="Rill", repin=True):
        path = self.desk.folder / (name + ".json")
        rows = decode(path.read_bytes())
        rows[case][key] = row
        path.write_bytes(packed(rows))
        # Exercise semantic checks independently of the packaged byte checks.
        if repin:
            self.desk.pins = fixture_pins(self.desk.folder)

    def test_three_independent_expectations(self):
        for case, used, budget, excess, flags, gross, net, paid, dd in [
            ("Rill", 315, 225, 90, ["CAP_BREACH"], 224, 210, 14, 168),
            ("Slate", 240, 360, 0, [], -68, -80, 12, 128),
            ("Cinder", 234, 286, 0, [], None, None, None, None),
        ]:
            with self.subTest(case=case):
                record = play(self.desk, request(self.desk, case))
                initial, pre, end = record["initial"], record["pre"], record["final"]
                a = pre["entry"]
                self.assertEqual((a["used"], a["budget"], a["excess"], a["flags"]),
                                 (used, budget, excess, flags))
                self.assertEqual(a["process"]["action_review"], "WITHIN_DECLARED_CONSTRAINT")
                self.assertEqual(a, end["entry"])
                self.assertEqual(initial["first"], end["report"]["first"])
                self.assertEqual(pre["report"]["second"], end["report"]["second"])
                self.assertIsNone(pre["result"]["net"])
                self.assertEqual(end["result"]["real_execution"], "UNKNOWN")
                self.assertEqual(end["result"]["net"], net)
                sim = end["report"]["simulation"]
                self.assertEqual(sim["sampled_drawdown"], dd)
                self.assertEqual(sim["risk_at_actual_size"], used)
                self.assertEqual(sim["within_entry_budget"], used <= budget)
                if net is None:
                    self.assertEqual(end["result"]["state"], "UNKNOWN")
                    self.assertEqual(end["report"]["known_path"][-1]["value"], 886)
                    self.assertIsNone(sim["receipt"])
                    self.assertIsNone(sim["outcome"])
                    self.assertIsNone(sim["marked_pnl"])
                else:
                    self.assertEqual(sim["receipt"]["paid_fee"], paid)
                    self.assertEqual(sim["outcome"]["gross"], gross)
                    self.assertEqual(sim["marked_pnl"][-1], net)
                self.assertEqual(self.desk.replay(packed(record)), record)

    def test_fresh_counterfactual_and_reverse_control(self):
        self.desk = larch(self.folder)
        data = request(self.desk, "Larch")
        base = play(self.desk, data)
        a = base["pre"]["entry"]
        self.assertEqual((a["flags"], a["used"], a["budget"]), ([], 320, 320))
        changed = copy.deepcopy(data)
        changed["terms"]["cap"] = 7
        reduced = play(self.desk, changed)
        b = reduced["pre"]["entry"]
        self.assertEqual((b["flags"], b["used"], b["budget"]), (["CAP_BREACH"], 320, 280))
        self.assertEqual(base["final"]["result"], reduced["final"]["result"])
        self.assertEqual(base["final"]["result"]["net"], 200)
        self.change("close", "receipt", [16,16,1577], "Larch")
        reversed_end = play(self.desk, data)
        self.assertEqual(packed(reversed_end["pre"]), packed(base["pre"]))
        self.assertEqual(reversed_end["final"]["result"]["net"], -120)
        self.assertRaises(Fault, self.desk.replay, packed(base))

    def test_no_read_ahead(self):
        d = self.desk
        data = request(d)
        (d.folder / "close.json").rename(self.folder / "later.json")
        sealed = d.prepare(data)
        self.assertEqual(sealed["pre"]["report"]["known_path"], [])
        self.assertIsNone(sealed["pre"]["report"]["simulation"]["outcome"])
        self.assertRaises(Fault, d.reveal, sealed)
        (d.folder / "context.json").rename(self.folder / "hidden.json")
        plan = {k: data[k] for k in ("case", "source", "terms")}
        self.assertNotIn("C3", [r["id"] for r in d.plan(plan)["observations"]])

    def test_required_calls_and_no_future_fields(self):
        for field in ("intent", "decision"):
            data = request(self.desk)
            del data[field]
            self.assertRaises(Fault, self.desk.prepare, data)
        for field, key, value in [
            ("decision","risk_call",""), ("decision","action",""), ("decision","fill",1300),
            ("decision","basis",["C4"]), ("intent","basis",["C3"]), ("intent","reason","short"),
            ("terms","cap",True), ("terms","units",13), ("terms","fee",-1),
            ("terms","risk",1275), ("terms","risk",0), ("terms","cap",0),
        ]:
            data = request(self.desk)
            data[field][key] = value
            with self.subTest(field=field, key=key):
                self.assertRaises(Fault, self.desk.prepare, data)
        data = request(self.desk)
        del data["decision"]["risk_call"]
        self.assertRaises(Fault, self.desk.prepare, data)

    def test_chronology_and_incompatible_sources(self):
        for name, key, value in [
            ("context","event",12), ("context","known",13), ("close","label","Slate"),
            ("close","revision",2), ("close","revision",True), ("close","entry",1274),
            ("close","receipt",[16,15,1307]), ("close","receipt",[16,17,1307]),
            ("close","receipt",[16,16,None]), ("close","receipt",[16,16,True]),
            ("close","marks",[[14,14,1],[13,13,2],[15,15,3],[16,16,4]]),
            ("close","marks",[[13,13,1],[14,14,2],[15,15,3],[16,17,4]]),
        ]:
            with self.subTest(name=name, key=key, value=value):
                shutil.copyfile(CASES / (name+".json"), self.desk.folder / (name+".json"))
                self.change(name, key, value)
                self.assertRaises(Fault, play, self.desk, request(self.desk))
                shutil.copyfile(CASES / (name+".json"), self.desk.folder / (name+".json"))
                self.desk.pins = fixture_pins(self.desk.folder)

    def test_cross_case_receipt_bytes_rejected_only_on_reveal(self):
        d = self.desk
        original = d.prepare(request(d))
        path = d.folder / "close.json"
        path.write_bytes(path.read_bytes().replace(b"[16,16,1307]", b"[16,16,2423]"))
        self.assertEqual(original, d.prepare(request(d)))
        with self.assertRaises(Fault) as exc:
            d.reveal(original)
        self.assertEqual(exc.exception.code, "INCOMPATIBLE_STAGE")

    def test_superseded_revision_cannot_relabel_old_locks(self):
        d = self.desk
        old = play(d, request(d))
        for name in PINS:
            self.change(name, "revision", 2)
        new = play(d, request(d))
        self.assertNotEqual(old["initial"]["seal"], new["initial"]["seal"])
        self.assertEqual(old["final"]["result"], new["final"]["result"])
        old["request"]["source"] = new["request"]["source"]
        self.assertRaises(Fault, d.replay, packed(old))

    def test_stale_context_and_plan(self):
        d = self.desk
        data = request(d)
        locked = d.prepare(data)
        self.change("context", "c3", 341)
        self.assertRaises(Fault, d.reveal, locked)
        self.change("plan", "cap", 8)
        self.assertRaises(Fault, d.prepare, data)

    def test_spliced_valid_records_and_changed_judgment(self):
        d = self.desk
        original = play(d, request(d))
        other = play(d, request(d, "Slate"))
        for key in ("initial", "pre", "final"):
            splice = dict(original)
            splice[key] = other[key]
            self.assertRaises(Fault, d.replay, packed(splice))
        for key, value in (("risk_call","over"), ("confidence","low")):
            edit = copy.deepcopy(original)
            edit["request"]["decision"][key] = value
            self.assertRaises(Fault, d.replay, packed(edit))
        edit = copy.deepcopy(original)
        edit["pre"]["report"]["second"]["locked_ns"] = "10"
        self.assertRaises(Fault, d.reveal, {k:v for k,v in edit.items() if k != "final"})
        edit = copy.deepcopy(original)
        edit["request"]["terms"]["cap"] = 7
        self.assertRaises(Fault, d.replay, packed(edit))

    def test_no_position_is_distinct_from_unknown(self):
        for action in ("wait", "pass", "abstain"):
            data = request(self.desk)
            data["decision"]["action"] = action
            record = play(self.desk, data)
            self.assertIsNone(record["pre"]["entry"]["used"])
            self.assertIsNone(record["final"]["result"]["net"])
            self.assertEqual(record["final"]["result"]["state"], "NO_POSITION")
            self.assertIsNone(record["final"]["report"]["simulation"]["receipt"])

    def test_conflict_and_missing_context_are_separate_from_cap(self):
        for context, status, flag in ((590, "CONFLICT", "CONSTRAINT_DEVIATION"),
                                      (None, "INSUFFICIENT", "UNSUPPORTED_ACTION")):
            self.change("context", "c3", context, "Slate")
            data = request(self.desk, "Slate")
            data["decision"]["basis"] = ["F3"]
            pre = play(self.desk, data)["pre"]["entry"]
            self.assertEqual(pre["process"]["eligibility"], status)
            self.assertEqual(pre["flags"], [flag, "READING_DIFFERS"])

    def test_web_order_and_reset(self):
        r = Run()
        first = r.key
        self.assertRaises(ValueError, r.post, dict(cmd="reveal", key=first))
        self.assertRaises(ValueError, r.post, dict(cmd="download", key=first))
        data = request(r.desk)
        r.post(dict(cmd="intent", key=first, **{k:str(v) for k,v in data["terms"].items()},
                    **dict(data["intent"], basis="C2")))
        self.assertNotIn("Simulated net", page(r))
        self.assertRaises(Fault, r.post, dict(cmd="restart", case="Slate", key=first))
        second = r.key
        decision = dict(data["decision"], cmd="decision", key=second, basis="C3")
        self.assertRaises(Fault, r.post, dict(decision, risk_call=""))
        self.assertRaises(ValueError, r.post, dict(cmd="reveal", key=second))
        r.post(decision)
        self.assertIn("Cap breach", page(r))
        self.assertNotIn("1307", page(r).split("Entry receipt")[0].split("<section>")[-1].split("</section>")[0])
        self.assertIsNone(r.result)
        key = r.key
        r.post(dict(cmd="reveal", key=key))
        self.assertIn("+210¢", page(r))
        self.assertRaises(Fault, r.post, dict(cmd="reveal", key=key))
        r.post(dict(cmd="restart", case="Rill", key=r.key))
        self.assertIsNone(r.result)
        self.assertIsNone(r.locked)
        self.assertNotIn("Simulated net", page(r))

    def test_strict_wire(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":1.5}', b'{"a":NaN}', b'[]', b" " * 65537):
            self.assertRaises(Fault, decode, raw)

    def test_new_process_first_output_and_corruption(self):
        def run(cmd, data, ok=True):
            path = self.folder / "input.json"
            path.write_bytes(data)
            result = subprocess.run([sys.executable, "-I", "-B", ROOT / "review.py", cmd, path],
                                    cwd=self.folder, capture_output=True)
            self.assertEqual(result.returncode, 0 if ok else 1)
            if not ok:
                self.assertEqual(result.stdout, b"")
                self.assertNotIn(b"Traceback", result.stderr)
            return result.stdout
        data = request(self.desk)
        a = run("run", packed(data))
        self.assertEqual(a, run("run", packed(data)))
        self.assertEqual(a, run("replay", a))
        self.assertEqual(a, packed(play(self.desk, data)))
        run("replay", a[:-1], False)
        run("replay", a.replace(b'"net":210', b'"net":211'), False)
        run("replay", b'{"request":null}', False)
        data["decision"].pop("risk_call")
        run("run", packed(data), False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
