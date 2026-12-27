# Bring your own synthetic episode

Use one local folder for one fictional episode. You control its prices, context, terms, closing marks and optional fill. The evaluator uses the original eight opening observations and the same decision rules as the packaged reviewer.

## Review an episode

Run from the project root with Python 3.12. The included `example/` folder is an editable source, separate from the three packaged cases.

```sh
python3 -I -B review.py serve --source example
```

Open the loopback address printed by the command. Record your intent. After the next point arrives, record your reading, action and risk call. **Save entry before reveal** downloads `entry.json`. Reveal, then save `review.json`. Keep the source folder with both downloads. To check them from another process, supply their actual paths.

```sh
python3 -I -B review.py replay entry.json --source example > checked-entry.json
python3 -I -B review.py replay review.json --source example > checked-review.json
cmp entry.json checked-entry.json
cmp review.json checked-review.json
```

An entry can stay within its size cap even when the action conflicts with the evidence. Check all three rows for evidence, reading and action before looking at the payoff. A closing quote alone cannot establish proceeds.

## Author a different timeline

Use a new folder and a fictional label. For a review without advance knowledge of the closing values, have someone else prepare the source. The application stages reads, but the files are ordinary inspectable JSON.

1. **Plan.** Copy only `example/plan.json` into the new folder as `plan.json`. Change the label, revision, terms and the last number of each row. The label is 1–32 characters, starts with an ASCII letter or digit and may also contain interior spaces, periods, underscores or hyphens. Use a positive integer revision. Keep the schema and row positions. The plan alone can open the browser or generate the first editable request.
2. **Context.** Run the first command below. Keep its label and plan digest. For a point first known at t12, change `"c3":null` to e.g. `"c3":["C3",11,12,528]`. Keep null if unavailable. Save before locking the intent. The decision screen needs this file.
3. **Close.** Only after saving context, run the second command. Replace the final null in each mark row with a positive integer. A full simulated closing fill uses e.g. `"receipt":["FILL",16,16,2150]`. Leave the receipt null if no fill is known. When C3 was absent at t12 and first became known at t13, put it in `"late":["C3",11,13,528]` here. Otherwise leave late null. The closing file is needed only for reveal and final replay.

These commands assume the folder is called `mine`. Each redirection creates or replaces the named file. Use a fresh directory for a revision you want to keep.

```sh
python3 -I -B review.py draft context --source mine > mine/context.json
# Edit and save mine/context.json before the next command.
python3 -I -B review.py draft close --source mine > mine/close.json
```

Start the reviewer with `python3 -I -B review.py serve --source mine`. You can change the proposed units, cap, risk and fee on screen before the first lock. Those overrides belong to the decision record. Editing the underlying plan file creates a different source and requires regenerating context and close. Editing the context requires regenerating close.

### Accepted observations

Each row is `[id, event_tick, first_known_tick, value]`. Value is an integer from 1 to 999999. Prices are synthetic cents. Context is a separate index. These are the exact slots supported by the original evaluator.

| File | Admitted observations | First use |
| --- | --- | --- |
| plan.json | C1 at 3, C2 at 7, P7 at 7, P9 at 9, P10 at 10, P11 at 11, each known immediately | Setup at t11 |
| context.json | C3 at 11, known at 12, or null | After valid intent |
| close.json | Optional late C3 at 11 known at 13, M13 through M16 at their own ticks, optional FILL at 16 known at 16 | After valid entry lock and reveal |

The last opening price is the fixed entry. P9, P10 and P11 map to F1–F3. P7, P9 and P11 map to S1–S3. A single point supplies both frames at shared ticks. A delayed row in an earlier file is rejected, never shifted into an earlier slot. Arbitrary sampling, partial fills and live feeds are outside this format.

Files must be regular UTF-8 JSON objects up to 65,536 bytes. Use whole numbers and distinct keys. The adapter checks label and canonical SHA-256 links from plan to context to close. No future hash enters an earlier decision. Full replay checks the closing source even when no position was taken. The links detect mismatches relative to the supplied files. They cannot prove identity, original authorship, truth or timing.

## Review in a terminal

With `--source`, each `run` advances **one** step. `replay` rebuilds an unedited output at its own cutoff. Keep originals for replay and edit copies for the next step.

```sh
python3 -I -B review.py draft request --source mine > first.json
python3 -I -B review.py replay first.json --source mine > checked.json
cmp first.json checked.json
cp first.json intent.json
# Fill intent in intent.json. Only plan.terms may also change.
python3 -I -B review.py run intent.json --source mine > second.json
cp second.json decision.json
# Fill only decision in decision.json, including risk_call.
python3 -I -B review.py run decision.json --source mine > entry.json
# Inspect pre.entry before choosing to reveal.
python3 -I -B review.py run entry.json --source mine > review.json
```

Both answers require an action (`wait`, `pass`, `abstain`, `act`), reading (`candidate` for aligned, `weak` for ambiguous, `conflict` or `insufficient`), confidence (`low`, `medium`, `high`), a printable reason of 8–600 characters and a nonempty list of distinct visible observation IDs in `basis`. The decision also requires `risk_call` of `within` or `over`. Read `observations` in the first file and `pending.view.observations` in the second. A refusal returns a nonzero status with no JSON output. Correct the earliest invalid input before continuing.
