"""Public adapter checks using only separately staged fictional inputs."""
from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from desk import Desk, packed
from p5lab.corpus import decode
from p5lab.matching import Fault, digest
from timeline import Timeline
from review import Run


def intent():
    return dict(action="wait", reading="insufficient", confidence="low",
                reason="I still need the third context observation.", basis=["C2"])


def action():
    return dict(action="act", reading="conflict", confidence="medium", basis=["C3"],
                reason="Context falls. Test the proposed long despite the conflict.", risk_call="within")


class TimelineTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.t = Timeline(self.folder)
        self.files = {name: self.folder / (name + ".json") for name in ("plan", "context", "close")}
        for f in self.files.values():
            shutil.copyfile(ROOT / "example" / f.name, f)

    def change(self, name, **fields):
        path = self.files[name]
        path.write_bytes(packed(dict(decode(path.read_bytes()), **fields)))

    def pending(self):
        return self.t.advance(dict(self.t.draft("request"), intent=intent()))

    def lock(self, **edits):
        return self.t.advance(dict(self.pending(), decision=dict(action(), **edits)))

    def test_three_separate_entry_questions_and_arithmetic(self):
        locked = self.lock()
        entry = locked["pre"]["entry"]
        self.assertEqual(locked["initial"]["first"]["process"]["eligibility"], "INSUFFICIENT")
        self.assertEqual([f["shape"] for f in entry["geometry"]["frames"]],
                         ["turning", "rising", "falling"])
        p = entry["process"]
        self.assertEqual((p["eligibility"], p["reading_relation"], p["action_review"], p["size_review"]),
                         ("CONFLICT", "AGREES_WITH_GEOMETRY", "CONSTRAINT_DEVIATION", "WITHIN_CAP"))
        self.assertEqual((entry["used"], entry["budget"], entry["excess"]), (240, 240, 0))
        self.assertEqual(entry["flags"], ["CONSTRAINT_DEVIATION"])
        final = self.t.advance(locked)["final"]
        sim = final["report"]["simulation"]
        self.assertEqual(entry, final["entry"])
        self.assertEqual(sim["outcome"], dict(gross=-24, net=-48, fill_minus_final_mark=-30))
        self.assertEqual(sim["receipt"]["paid_fee"], 24)
        self.assertEqual(sim["marked_pnl"], [0, -66, 78, 18, -48])
        self.assertEqual(sim["sampled_drawdown"], 126)
        self.assertEqual(self.lock(reading="candidate")["pre"]["entry"]["flags"],
                         ["CONSTRAINT_DEVIATION", "READING_DIFFERS"])
        self.assertEqual(self.lock(risk_call="over")["pre"]["entry"], entry)
        passed = self.lock(action="pass")
        self.assertEqual(passed["pre"]["entry"]["process"]["action_review"], "SUPPORTED_CONFLICT_PASS")
        self.assertEqual(self.t.advance(passed)["final"]["result"]["state"], "NO_POSITION")

    def test_absent_and_malformed_future_files_cannot_affect_earlier_steps(self):
        first, second, locked = self.t.draft("request"), self.pending(), self.lock()
        for name, stages in (("close", [first, second, locked]), ("context", [first])):
            for missing in (False, True):
                path = self.files[name]
                if missing:
                    path.unlink()
                else:
                    path.write_bytes(b'{"future":')
                for stage in stages:
                    self.assertEqual(self.t.replay(packed(stage)), stage)
                if name == "close":
                    self.assertEqual(self.lock(), locked)
                    self.assertRaises(Fault, self.t.advance, locked)
                else:
                    self.assertEqual(self.t.draft("request"), first)
                    self.assertRaises(Fault, self.pending)
        self.assertEqual(len(first["observations"]), 8)
        self.assertTrue(all(max(r["event"], r["known"]) <= 11 for r in first["observations"]))
        self.assertEqual(second["pending"]["view"]["added"],
                         [dict(id="C3", frame="context", event=11, known=12, value=794)])
        self.assertIsNone(locked["pre"]["result"]["net"])
        self.assertEqual(locked["pre"]["report"]["known_path"], [])

    def test_late_context_cannot_be_backdated_or_cited(self):
        self.change("context", c3=None)
        self.files["close"].write_bytes(packed(dict(self.t.draft("close"), late=["C3", 11, 13, 794],
            marks=[[f"M{t}", t, t, 3000+t] for t in range(13, 17)])))
        self.assertRaises(Fault, self.lock)  # C3 cannot be cited at t12
        locked = self.lock(basis=["C2"], reading="insufficient")
        self.assertEqual(locked["pre"]["entry"]["flags"], ["UNSUPPORTED_ACTION"])
        self.assertIsNone(locked["pre"]["entry"]["context"])
        final = self.t.advance(locked)["final"]
        self.assertEqual(final["entry"], locked["pre"]["entry"])
        self.assertEqual(final["report"]["late"],
                         [dict(id="C3", frame="context", event=11, known=13, value=794)])
        self.assertEqual(final["result"]["state"], "UNKNOWN")

    def test_role_event_knowledge_and_value_are_strict(self):
        # No earlier decision can be revised using a later-known or misplaced value.
        for stage, key, index, invalid in (
            ("plan", "rows", 1, [["C1",7,7,800], ["C2",7,12,800], ["C2",8,7,800],
                                 ["C2",7,7,True], ["C2",7,7,0], ["C2",7,7,8,9]]),
            ("context", "c3", None, [["C3",11,13,794], ["C3",12,12,794],
                                      ["C3",11,10,794], ["C2",11,12,794], ["C3",11,12,None]]),
            ("close", "marks", 2, [["M15",15,17,3152], ["M16",16,16,3152],
                                  ["M15",15,14,3152], ["FILL",15,15,3152]]),
            ("close", "receipt", None, [["M16",16,16,3122], ["FILL",16,17,3122],
                                        ["FILL",16,15,3122], ["FILL",16,16,False]]),
            ("close", "late", None, [["C3",11,13,794]]),
        ):
            path = self.files[stage]
            saved = path.read_bytes()
            for value in invalid:
                with self.subTest(stage=stage, key=key, value=value):
                    doc = decode(saved)
                    if index is None:
                        doc[key] = value
                    else:
                        doc[key][index] = value
                    path.write_bytes(packed(doc))
                    with self.assertRaises(Fault):
                        self.t.advance(self.lock())
            path.write_bytes(saved)

    def test_source_links_and_stale_replay(self):
        first, second, locked = self.t.draft("request"), self.pending(), self.lock()
        record = self.t.advance(locked)
        self.assertEqual(first["plan"]["source"], digest(self.t.read("plan")))
        self.assertEqual(record["close_source"], digest(self.t.read("close")))
        self.assertRaises(Fault, Desk().replay, packed(record))
        self.change("close", label="Other")
        self.assertRaises(Fault, self.t.advance, locked)
        self.change("close", label="Tarn-42", context="0"*64)
        self.assertRaises(Fault, self.t.advance, locked)
        self.change("context", label="Other")
        self.assertRaises(Fault, self.pending)
        self.change("context", label="Tarn-42", c3=["C3",11,12,803])
        self.assertRaises(Fault, self.t.advance, dict(second, decision=action()))
        self.assertRaises(Fault, self.t.advance, locked)
        self.assertRaises(Fault, self.t.advance, self.lock())
        self.assertRaises(Fault, self.t.replay, packed(record))
        self.change("plan", revision=4)
        self.assertRaises(Fault, self.t.replay, packed(first))
        self.assertRaises(Fault, self.t.advance, dict(first, intent=intent()))
        self.assertRaises(Fault, self.pending)  # old context, new plan

    def test_malformed_early_data_never_triggers_a_future_read(self):
        reads = []
        original = self.t.read
        def tracked(name):
            reads.append(name)
            return original(name)
        self.t.read = tracked
        first, second, locked = self.t.draft("request"), self.pending(), self.lock()
        final = self.t.advance(locked)
        bad = deepcopy(first)
        bad["observations"][0]["known"] = 12
        bad["intent"] = intent()
        reads.clear()
        self.assertRaises(Fault, self.t.advance, bad)
        self.assertRaises(Fault, self.t.advance, dict(first, intent=dict(intent(), basis=["C3"])))
        bad = deepcopy(second)
        bad["pending"]["initial"]["first"]["view"]["observations"][0]["known"] = 12
        self.assertRaises(Fault, self.t.advance, dict(bad, decision=action()))
        self.assertRaises(Fault, self.t.replay, packed(bad))
        self.assertRaises(Fault, self.t.replay, packed(dict(locked, initial=None)))
        self.assertNotIn("context", reads)
        self.assertRaises(Fault, self.t.advance, dict(second, decision=dict(action(), risk_call="")))
        bad = deepcopy(locked)
        bad["pre"]["entry"]["used"] = 0
        self.assertRaises(Fault, self.t.advance, bad)
        self.assertRaises(Fault, self.t.replay, packed(dict(final, pre=bad["pre"])))
        self.change("context", c3=["C3",11,13,794])
        self.assertRaises(Fault, self.pending)
        self.assertNotIn("close", reads)

    def test_fill_only_and_unused_receipt(self):
        locked = self.lock()
        passed = self.t.advance(self.lock(action="pass"))
        original = self.t.advance(locked)
        self.change("close", receipt=["FILL",16,16,3160])
        self.assertEqual(locked, self.lock())
        self.assertEqual(self.t.advance(locked)["final"]["result"]["net"], 78)
        for old in (passed, original):
            self.assertRaises(Fault, self.t.replay, packed(old))
        self.change("close", receipt=None)
        final = self.t.advance(locked)["final"]
        self.assertEqual(final["report"]["known_path"][-1]["value"], 3169)
        self.assertEqual(final["result"]["state"], "UNKNOWN")
        self.assertIsNone(final["result"]["net"])

    def test_new_source_can_share_a_label_without_aliasing_packaged_data(self):
        self.change("plan", label="Slate", revision=19, terms=dict(units=3, cap=4, risk=60, fee=3),
                    rows=[["C1",3,3,71],["C2",7,7,84],["P7",7,7,510],["P9",9,9,520],
                          ["P10",10,10,539],["P11",11,11,550]])
        self.files["context"].write_bytes(packed(dict(self.t.draft("context"), c3=["C3",11,12,110])))
        self.files["close"].write_bytes(packed(dict(self.t.draft("close"),
            marks=[[f"M{t}", t, t, 530+t] for t in range(13,17)], receipt=["FILL",16,16,553])))
        record = self.t.advance(self.lock(reading="candidate"))
        self.assertEqual(record["pre"]["entry"]["process"]["eligibility"], "ALIGNED")
        self.assertEqual(record["pre"]["entry"]["used"], 189)
        self.assertEqual(record["final"]["result"]["state"], "SIMULATED")
        self.assertEqual(record["final"]["result"]["net"], 0)
        self.assertRaises(Fault, Desk().replay, packed(record))
        self.assertNotEqual(record["request"]["source"], Desk().template("Slate")["source"])

    def test_browser_export_before_close_and_stale_retry(self):
        run = Run(self.t)
        request = self.t.draft("request")
        terms = {k:str(v) for k, v in request["plan"]["terms"].items()}
        self.assertRaises(ValueError, run.post, dict(cmd="entry", key=run.key))
        run.post(dict(cmd="intent", key=run.key, **terms, **dict(intent(), basis="C2")))
        run.post(dict(cmd="decision", key=run.key, **dict(action(), basis="C3")))
        key = run.key
        self.files["close"].write_bytes(b"malformed")
        raw = run.post(dict(cmd="entry", key=key))
        self.assertEqual(raw, packed(self.lock()))
        self.assertRaises(Fault, run.post, dict(cmd="reveal", key=key))
        self.assertEqual(run.step, 3)
        self.assertIsNone(run.result)
        shutil.copyfile(ROOT / "example/close.json", self.files["close"])
        run.post(dict(cmd="reveal", key=key))
        self.assertEqual(run.result["pre"], decode(raw)["pre"])
        self.assertRaises(Fault, run.post, dict(cmd="entry", key=key))

    def test_first_editable_request_through_fresh_processes(self):
        def cli(*args, valid=True):
            proc = subprocess.run([sys.executable, "-I", "-B", ROOT/"review.py", *args,
                                   "--source", self.folder], cwd=self.folder, capture_output=True)
            self.assertEqual(proc.returncode, 0 if valid else 1, proc.stderr)
            if not valid:
                self.assertEqual(proc.stdout, b"")
                self.assertNotIn(b"Traceback", proc.stderr)
            return proc.stdout
        file = self.folder / "input.json"
        raw = cli("draft", "request")
        self.assertEqual(raw, cli("draft", "request"))
        for edit in (dict(intent=intent()), dict(decision=action()), {}, None):
            file.write_bytes(raw)
            self.assertEqual(cli("replay", file), raw)
            if edit is not None:
                file.write_bytes(packed(dict(decode(raw), **edit)))
                raw = cli("run", file)
        self.assertEqual(raw, packed(self.t.advance(self.lock())))
        file.write_bytes(raw.replace(b'"net":-48', b'"net":-49'))
        cli("replay", file, valid=False)
        self.change("plan", revision=True)
        cli("draft", "request", valid=False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
