# Source manifest

The original PoC-5 manual path supplies the decision records, process flags, risk arithmetic and payoff. This package contains only the code needed for the manual synthetic exercise and the local reviewer. The synthetic timeline adapter leaves every file under `asof/` and `p5lab/` byte-identical to the published base. The evaluator remains limited to its native ticks.

## Original code

The whole-file rows are byte copies. The remaining rows preserve each named Python declaration byte for byte. Module headers and imports are reduced for this edition. Original Indonesian strings are retained in the machine-readable records. The browser renders English labels.

| File | Original content | Role |
| --- | --- | --- |
| `asof/__init__.py` | Whole empty file | Package boundary |
| `asof/manual.py` | Whole file | Input limits, observations, marks and full-fill simulation |
| `asof/domain.py` | require | Validation |
| `asof/episode.py` | visible, geometry, answer, process | Event and knowledge cutoffs, reading and action checks |
| `asof/pair.py` | sealed, project, answer, assessment, decision, report | Linked intent and action, staged reports |
| `asof/quality.py` | seal, entry, brief | Entry-only arithmetic, flags and separate outcome state |
| `asof/risk.py` | full_fill, sampled_decline | Net after fees and sampled decline |
| `p5lab/matching.py` | Fault, canonical, digest, fail, exact | Canonical bytes, digests, schema checks |
| `p5lab/books.py` | check | Input guard |
| `p5lab/acquire.py` | object_pairs, unsupported | Reject duplicate keys and non-integer JSON numbers |
| `p5lab/corpus.py` | decode | Bounded strict JSON decoding |

Only variant M is constructed. The original report function retains an unreachable alternative branch for other variants. Those modes and their dependencies are deliberately absent. The supported entry points are the commands in the README. There is no fallback evaluator.

## Reviewer additions

- `desk.py` binds the plan revision, explicit risk judgment and proposed size to the operations. It reads each stage separately, checks its bytes and chronology, invokes the original functions and reconstructs saved records. The synthetic recording stamps 11 and 12 encode order only. The original actor field names a software role.
- `episodes/plan.json`, `episodes/context.json` and `episodes/close.json` contain three newly authored synthetic episodes. Price rows use event tick, knowledge tick and value. The closing receipt is a separate triple or null. Each file is checked against its own SHA-256 at first use. The pre-outcome operation does not depend on later file hashes.
- `timeline.py` admits one reviewer-supplied synthetic source. It validates row identity, ticks, stage links and input bounds, then delegates decisions, risk and settlement to the same manual path. The source is selected locally at startup. No path can be supplied through the browser.
- `example/plan.json`, `example/context.json` and `example/close.json` are a newly written, editable synthetic example. Their label and values carry no special meaning in the application. `TIMELINE.md` documents the source contract and `test_timeline.py` exercises it.
- `review.py`, `pages.py` and `style.css` implement the loopback form flow, English presentation, export and command line. There are no remote assets or background services.
- `p5lab/__init__.py` is an empty package marker. `test_review.py` contains the offline tests and a separate synthetic control.
- `README.md` and this file document the exercise. `SHA256SUMS` lists the distributed reviewer files. Git metadata and repository-only CI files under `.github/` are outside that list. On systems with GNU coreutils run `sha256sum -c SHA256SUMS` from this directory.

File hashes and deterministic replay detect inconsistent bytes relative to the supplied references. Anyone able to replace both data and references could create a different package. Verify the ZIP digest against the separately received value before relying on it.
