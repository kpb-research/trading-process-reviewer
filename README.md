# PoC-5 · Was the entry defensible?

A profitable trade can exceed its risk limit. A loss can follow every declared entry rule. In this offline exercise, you judge the proposed trade while its closing price is still withheld. Then you compare the frozen entry assessment with the simulated payoff.

Use the three packaged episodes or [bring your own synthetic timeline](TIMELINE.md). Both paths use the PoC-5 manual evaluator and fictional prices in synthetic cents. No account, package installation, external service or model is needed.

## Review your own prices and context

Try a different trajectory in the supplied example folder.

```sh
python3 -I -B review.py serve --source example
```

The fast price series turns, the slower series rises and the last context point arrives after your intent. Can you read the evidence correctly and still choose an unsupported action? Check the reading, action and size separately. Save the t12 entry before revealing the outcome.

[Create your own episode](TIMELINE.md) by editing six opening points and supplying the later context and close separately. The opening works with the plan alone. You can assess and replay the entry without a closing file.

## Run the packaged exercise

Extract the entire archive. In a terminal inside the extracted folder, use Python 3.12.

```sh
python3 -I -B review.py serve
```

Open the loopback address printed by the command in one browser tab on that computer. Leave the terminal running. Stop with Ctrl+C. Restarting clears the in-memory session. Save a replay before switching episodes if you want to keep it. Use only fictional reasons.

1. **Read the setup at t11.** Start with Rill. Keep the initial numbers for the first run. Record your intent, reading, confidence, one observation and a short reason. The last context point is still unavailable. An intent to wait keeps the next choice open.
2. **Decide at t12.** Inspect the new context point. Choose an action and independently judge whether the proposed size fits the budget. Cite a visible observation and explain your reading. Lock both judgments. To examine the proposed long as an experiment, choose **Act** even if you flagged its risk. Wait, Pass and Abstain create no simulated position.
3. **Read the entry assessment first.** Compare the permitted size with the size taken, the arithmetic and the evidence flags. Keep the entry receipt in view. No closing evidence has been read yet.
4. **Reveal the outcome at t16.** Compare the last mark with the closing fill. Save the replay file. Repeat with Slate and Cinder. Selecting any episode starts a fresh review and invalidates the prior form.

The three series must each rise at both intervals for an aligned long. The two price series share a price scale. Context is an independent index. Each sparkline has its own vertical range. In the packaged episodes, the context point C3 occurs at t11 and becomes known at t12. Earlier decisions cannot cite it.

## Try the distinguishing edit

Restart Rill. Change **only Unit cap from 5 to 7**. Keep the proposed units and both sets of answers identical, including the risk call, to isolate the effect. Choose Act at t12 on both runs. The risk flag should change at equality. The closing fill and net should match. Changing the number of units would change both the exposure and the payoff.

The plan accepts 1–12 whole units and a cap of 1–12. Per-unit risk is a positive integer below the entry price. The fee is 0–9999 cents per unit. A fee enters the risk allowance and is deducted once at settlement.

| Quantity | Calculation |
| --- | --- |
| Unit exposure | Risk per unit + fee per unit |
| Budget | Unit cap × unit exposure |
| Used | Units taken × unit exposure |
| Excess | Greater of zero and used minus budget |
| Simulated net | Units taken × (closing fill − entry − fee per unit) |

An entry can have separate size, action and reading flags. The risk call records your judgment and does not drive the evaluator. A cap breach remains visible even when the action fits the context. A missing closing fill leaves payoff **UNKNOWN**, even when the final mark is available. A choice to stay out is **NO_POSITION**. Neither state is a zero return.

<details>
<summary>Check the arithmetic after your review</summary>

These figures assume the default plans and Act at t12. An aligned reading agrees with the complete context in each episode.

| Episode | Risk used / budget | Size review | Last mark / fill | Net |
| --- | --- | --- | --- | --- |
| Rill | 315 / 225 | 90 over | 1304 / 1307 | +210 |
| Slate | 240 / 360 | Within cap | 2426 / 2423 | −80 |
| Cinder | 234 / 286 | Within cap | 886 / missing | UNKNOWN |

Rill uses 7 × (43 + 2) cents of risk. The 5-unit budget covers only 225. Its gain of 7 × (1307 − 1275 − 2) cannot change that entry fact. Slate loses 4 × 20 cents despite acting within the declared constraints. In Cinder the last quote cannot prove an exit.

</details>

## Replay a packaged review and test both paths

Keep the saved JSON intact. From the extracted directory, point the first command at your downloaded file. Use a different output filename.

```sh
python3 -I -B review.py replay review.json > checked.json
cmp review.json checked.json
python3 -I -B test_review.py
python3 -I -B test_timeline.py
```

Replay rebuilds both decisions, the entry assessment and the final report from the saved request and the packaged evidence. It requires byte equality, including the final newline. A wrong episode, stale source, altered report or reformatted file is refused. Successful output is the same canonical UTF-8 JSON. The CLI returns a nonzero exit status on refusal. The tests use temporary files and fresh Python processes.

For a new scripted run of a packaged episode, copy just the top-level `request` object from a saved JSON record to `input.json`. Edit its `terms`, intent or decision. Keep the source reference and case together. This creates a new counterfactual and requires completed judgments. It cannot attest to what someone knew beforehand.

```sh
python3 -I -B review.py run input.json > new-review.json
```

For a custom source, include the same `--source DIR` on replay. The [staged CLI](TIMELINE.md#review-in-a-terminal) advances one decision at a time.

## What this establishes

This is a rule check for a synthetic long, fixed entry, whole units and an optional full closing fill. There is no order routing, partial execution, slippage model, stop execution, market validation or estimate of skill. A compliant loss shows only that the declared rules were followed. Real execution remains unknown.

The local user can inspect all files. The staged interface prevents accidental look-ahead in the exercise. It cannot establish blindness, authorship, a trusted timestamp or tamper resistance against someone who can replace the code. The local server is single-user and keeps no database. The downloaded JSON includes your reasons. Keep it private if applicable.

See [SOURCE.md](SOURCE.md) for the reused code, adapter boundaries and checksums.
