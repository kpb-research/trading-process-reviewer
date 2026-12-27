"""English presentation for staged synthetic review. No evaluation rules here."""
from html import escape as esc

TITLES = ("Read the setup", "Make the decision", "Check entry risk", "Compare the outcome")
TERM_LABELS = dict(units="Units", cap="Unit cap", risk="Risk / unit", fee="Fee / unit")
ACTIONS = dict(act="Act", wait="Wait", **{"pass": "Pass"}, abstain="Abstain")
READINGS = dict(candidate="Aligned", weak="Ambiguous", conflict="Conflict", insufficient="Insufficient")


def hidden(name, value):
    return f'<input type="hidden" name="{name}" value="{esc(value)}">'


def form(run, cmd, body, style=""):
    return (f'<form class="{style}" method="post" action="/" autocomplete="off">'
            + hidden("key", run.key) + hidden("cmd", cmd) + body + "</form>")


def button(text):
    return f'<button class="primary">{text}<span aria-hidden="true">→</span></button>'


def select(name, title, choices):
    opts = "".join(f'<option value="{esc(k)}">{esc(v)}</option>' for k, v in choices.items())
    return (f'<label>{title}<select name="{name}" required><option value="">Choose…</option>'
            f'{opts}</select></label>')


def radios(name, legend, options):
    choices = "".join(f'<label><input required name="{name}" type="radio" value="{k}">'
                      f'<span>{v}</span></label>' for k, v in options.items())
    return f'<fieldset><legend>{legend}</legend><div class="split">{choices}</div></fieldset>'


def trace(rows):
    # Equal-height sparklines show direction only, each on its own scale.
    low, high = min(r["value"] for r in rows), max(r["value"] for r in rows)
    x = lambda r: 7 + (r["event"] - rows[0]["event"]) * 146 // (rows[-1]["event"] - rows[0]["event"])
    y = lambda r: 37 - (r["value"] - low) * 30 // max(high - low, 1)
    points = " ".join(f'{x(r)},{y(r)}' for r in rows)
    dots = "".join(f'<circle cx="{x(r)}" cy="{y(r)}" r="3.4"/>' for r in rows)
    return (f'<svg aria-hidden="true" viewBox="0 0 160 44"><polyline points="{points}" '
            f'fill="none" stroke="currentColor" stroke-width="2"/>{dots}</svg>')


def evidence(run):
    view = run.view
    rows = view["observations"]
    body = ""
    for key, title in (("fast", "Fast"), ("slow", "Slow"), ("context", "Context")):
        group = [r for r in rows if r["frame"] == key]
        points = "".join(f'<div><small>{r["id"]} · t{r["event"]}</small>{r["value"]}</div>'
                         for r in group)
        if len(group) < 3:
            points += '<div><small>C3</small>—</div>'
        body += f'<div class="series"><strong>{title}</strong>{trace(group)}{points}</div>'
    terms = ""
    for name, label in TERM_LABELS.items():
        value = run.plan["terms"][name]
        limit = dict(units=12, cap=12, risk=view["plan"]["entry"] - 1, fee=9999)[name]
        field = (f'<input type="number" name="{name}" value="{value}" min="{int(name != "fee")}" '
                 f'max="{limit}" step="1" required>' if run.step == 1 else f'<b>{value}</b>')
        terms += f'<label>{label}{field}</label>'
    if run.step == 1:
        note = "C3 has not arrived. Only the two earlier context points are available."
        tag = "Editable plan"
    else:
        note = ("C3 occurred at t11 and became available at t12." if view["added"]
                else "C3 is still unavailable.")
        tag = "Locked plan"
    return f"""<section><div class="cap"><h2>Available evidence</h2><em>t{view['as_of']}</em></div>
    <p>Fast and slow show prices. Context uses a separate index. Each line has its own scale.</p>
    {body}<p class="note">{note}</p>
    <div class="cap"><h2>{tag}</h2><strong>Long · {view['plan']['entry']}¢</strong></div>
    <div class="terms">{terms}</div>
    <p>Each unit risks the stated amount plus one fee. The budget covers the unit cap.
    A long requires all three series to rise at each step.</p></section>"""


def choices(run):
    early = run.step == 1
    if early:
        title = "Your intent"
        description = "Record a provisional choice. Only the next decision can open a simulated position."
        risk = ""
    else:
        title = "Your decision"
        prior = ACTIONS[run.pending["intent"]["action"]]
        description = (f'Your intent was <b>{prior}</b>. Act uses the {run.plan["terms"]["units"]} '
                       'planned units. Any other choice opens no position.')
        risk = radios("risk_call", "Would the proposed size fit the budget?",
                      {"within": "Within budget", "over": "Over budget"})
    confidence = dict(low="Low", medium="Medium", high="High")
    citations = {r["id"]: f'{r["id"]} · {r["frame"]} · {r["value"]}' for r in run.view["observations"]}
    return f"""<section class="choices"><h2>{title}</h2><p>{description}</p>
    {radios("action", "Action", ACTIONS)}{risk}
    <div class="two">{select("reading", "Your reading", READINGS)}
    {select("confidence", "Confidence", confidence)}</div>
    {select("basis", "Cite one observation", citations)}
    <label>Reason <small>8–600 characters</small>
    <input type="text" name="reason" minlength="8" maxlength="600" required
           placeholder="What supports your choice?"></label>
    {button("Lock intent" if early else "Lock decision &amp; risk")}</section>"""


def row(key, value):
    return f'<div class="row"><dt>{key}</dt><dd>{value}</dd></div>'


def label(s):
    return esc(s.replace("_", " ").capitalize())


def assessment(run):
    pre = run.locked["pre"]
    entry, second = pre["entry"], pre["report"]["second"]
    proc, plan = entry["process"], second["view"]["plan"]
    call = run.locked["request"]["decision"]["risk_call"]
    call = {"within": "Within budget", "over": "Over budget"}[call]
    q = second["answer"]["units"]
    unit, used, budget = entry["unit"], entry["used"], entry["budget"]
    breach = "CAP_BREACH" in entry["flags"]
    verdict = label(proc["size_review"]) if q else "No position"
    flags = " · ".join(label(s) for s in entry["flags"]) or "None"
    reading = READINGS[second["answer"]["reading"]]
    agreement = "agrees" if proc["reading_relation"] == "AGREES_WITH_GEOMETRY" else "differs"
    conversion = ACTIONS[run.pending["intent"]["action"]] + " → " + ACTIONS[second["answer"]["action"]]
    context = label(proc["action_review"])
    if proc["action_review"] in ("UNSUPPORTED_ACTION", "CONSTRAINT_DEVIATION"):
        context = f'<span class="warn">{context}</span>'
    if q:
        bill = (row(f"Used · {q} × {unit}¢", f"{used}¢") +
                row("Over budget by", f"{entry['excess']}¢"))
    else:
        bill = row("Used", "Not applicable")
    return f"""<section><div class="cap"><h2>Entry assessment</h2><em>t12 · locked</em></div>
    <h3 class="{'warn' if breach else ''}">{verdict}</h3>
    <p>{q} units taken · {plan['size_cap']} allowed. Your call on the proposal was “{call}”.</p>
    <dl>{row('Risk + fee', f"{plan['risk_cents']}¢ + {plan['fee_cents']}¢ = {unit}¢")}
    {row(f"Budget · {plan['size_cap']} × {unit}¢", f"{budget}¢")}{bill}
    {row("Evidence", label(proc["eligibility"]))}
    {row("Your reading", f"{reading} · {agreement}")}
    {row("Intent → decision", conversion)}
    {row("Action vs. context", context)}
    {row("Flags", flags)}</dl><p class="seal">Entry receipt · {pre['seal'][:16]}</p></section>"""


def outcome(run):
    second = run.locked["pre"]["report"]["second"]
    if run.step == 3:
        a = second["answer"]
        save = form(run, "entry", '<button>Save entry before reveal</button>', "save") if run.custom else ""
        return f"""<section class="choices"><h2>Payoff still hidden</h2>
        <p>The decision and risk call are fixed. Neither the price path nor the closing receipt has been read.</p>
        <dl>{row("Intent", ACTIONS[run.pending["intent"]["action"]])}
        {row("Decision", ACTIONS[a["action"]])}{row("Evidence cited", esc(a["basis"][0]))}</dl>
        <blockquote>{esc(a["reason"])}</blockquote>
        {save}{form(run, "reveal", button("Reveal outcome"))}</section>"""
    final = run.result["final"]
    report, result = final["report"], final["result"]
    sim, path = report["simulation"], report["known_path"]
    if result["state"] == "NO_POSITION":
        headline, detail, fill = "No position", "A price move alone does not create a trade.", "Not applicable"
    elif result["state"] == "UNKNOWN":
        headline, detail, fill = "UNKNOWN", "The closing fill is missing. A mark cannot establish a payoff.", "Missing"
    else:
        headline = f"{result['net']:+d}¢"
        fill = str(sim["receipt"]["fill"]) + "¢"
        p = sim["plan"]
        detail = (f"{second['answer']['units']} × ({fill} − {p['entry']}¢ − {p['fee_cents']}¢). ")
        if "CAP_BREACH" in final["entry"]["flags"]:
            detail += "The closing price cannot undo a limit breach."
        elif not final["entry"]["flags"] and result["net"] < 0:
            detail += "The loss leaves the entry within the declared rules."
        else:
            detail += "The closing fill determines the net after fees."
    if report["late"]:
        detail += f' C3 arrived at t13 ({report["late"][0]["value"]}). It did not inform the entry.'
    marks = " · ".join(str(r["value"]) for r in path)
    return f"""<section class="choices"><div class="cap"><h2>Simulated net</h2><em>t16</em></div>
    <h3>{headline}</h3><p>{detail}</p><dl>{row("Marks · t13–16", marks)}
    {row("Last mark", str(path[-1]["value"]) + "¢")}{row("Closing fill", fill)}
    {row("Real execution", "UNKNOWN")}</dl>
    <p>The t12 assessment is unchanged. The file includes your answers and reasons.</p>
    {form(run, "download", button("Save replay file"))}</section>"""


def page(run):
    nav = "".join(f'<li class="{"active" if i == run.step else ""}">0{i} {s}</li>'
                  for i, s in enumerate(("Intent", "Decision", "Risk", "Payoff"), 1))
    switch = "".join(f'<button name="case" value="{esc(case)}" '
                     f'class="{"current" if case == run.case else ""}">'
                     f'{"Restart " if case == run.case and run.step > 1 else ""}{esc(case)}</button>'
                     for case in run.cases)
    hint = (f'Original plan · {run.plan["source"][:16]}' if run.custom
            else "Choosing an episode starts a new run.")
    if run.step <= 2:
        body = form(run, "intent" if run.step == 1 else "decision",
                    evidence(run) + choices(run), "grid")
    else:
        body = '<div class="grid">' + assessment(run) + outcome(run) + '</div>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{esc(run.case)} · {TITLES[run.step-1]} | PoC-5</title>
    <link rel="stylesheet" href="/style.css"></head><body>
    <header><div><b>PoC–5</b> Execution review<span>Offline · Synthetic</span></div></header>
    <main><div class="top"><h1>{TITLES[run.step-1]}</h1><ol>{nav}</ol></div>
    <div class="tabs"><strong>{"Your synthetic episode" if run.custom else "Episode"}</strong>{form(run, "restart", switch)}
    <small>{hint}</small></div>
    {body}<footer>All amounts in synthetic cents. No real orders, advice or model calls.
    Use fictional reasons only. One tab per session.</footer></main></body></html>"""
