"""A synthetic episode entered in three slices. No dependency on either built-in case."""
import re
from .domain import require
from . import risk

VERSION = "manual/1"
OPEN = {"label", "p7", "p9", "p10", "p11", "c1", "c2", "risk", "cap", "fee"}


def bounded(value, low=1, high=999999):
    require(type(value) is int and low <= value <= high, "MANUAL_INPUT")
    return value


def source(data, first=None):
    """Before lock 1 accept only t11 inputs. Lock 2 can add only C3 or explicit absence."""
    require(type(data) is dict and set(data) == ({"c3"} if first else OPEN), "MANUAL_INPUT")
    if first:
        prior = source(first["view"]["input"])
        require(first["variant"] == "M", "STALE")
        if data["c3"] is not None:
            prior["observations"].append(dict(id="C3", frame="context", event=11,
                                              known=12, value=bounded(data["c3"])))
        return dict(prior, input=data)
    require(type(data["label"]) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,31}",data["label"])
            and data["label"] == data["label"].strip(), "MANUAL_INPUT")
    p = dict(entry=bounded(data["p11"]), size_cap=bounded(data["cap"],1,12),
             risk_cents=bounded(data["risk"],1,data["p11"]-1), fee_cents=bounded(data["fee"],0,9999))
    rows = []
    for frame, prefix, ticks in (("fast","F",(9,10,11)), ("slow","S",(7,9,11)), ("context","C",(3,7))):
        for j,t in enumerate(ticks,1):
            value = data[f"c{j}" if frame=="context" else f"p{t}"]
            rows.append(dict(id=prefix+str(j), frame=frame, event=t, known=t, value=bounded(value)))
    return dict(version=VERSION, episode=data["label"], input=data, plan=p, observations=rows)


def ending(data, second):
    require(type(data) is dict and set(data)=={"late","marks","fill"}, "MANUAL_INPUT")
    require(type(data["marks"]) is list and len(data["marks"])==4, "MANUAL_INPUT")
    if data["late"] is not None:
        require(second["view"]["input"]["c3"] is None, "MANUAL_INPUT")
        bounded(data["late"])
    if data["fill"] is not None:
        require(second["answer"]["action"]=="act", "MANUAL_INPUT")
        bounded(data["fill"])
    for v in data["marks"]:
        bounded(v)
    return data


def evaluation(second, t, data):
    """Only admitted observations. Marked path has no fabricated fills or stop records."""
    a, plan = second["answer"], second["view"]["plan"]
    acting = a["action"]=="act"
    qty, fee = a["units"], plan["fee_cents"]
    budget = plan["size_cap"]*(plan["risk_cents"]+fee)
    risk_used = qty*(plan["risk_cents"]+fee) if acting else None
    path, late = [], []
    fill = None
    if t>12:
        require(data is not None, "MANUAL_END")
        if data["late"] is not None:
            late.append(dict(id="C3",frame="context",event=11,known=13,value=data["late"]))
        path=[dict(event=i,known=i,value=v) for i,v in enumerate(data["marks"][:t-12],13)]
        if t==16:
            fill=data["fill"]
    sim=dict(status="UNKNOWN" if acting else "NO_SIMULATED_FILL", plan=dict(plan,net_risk=budget),
             risk_at_actual_size=risk_used, within_entry_budget=risk_used<=budget if acting else None,
             receipt=None, attribution=None, outcome=None, marked_pnl=None, sampled_drawdown=None,
             assumption="Long sintetis, harga masuk t11 tetap di t12. Biaya per unit dibebankan saat penutupan t16. Tidak ada order riil.")
    if fill is not None:
        gross, net = risk.full_fill(plan["entry"], fill, qty, fee)
        marked=[0]+[qty*(r["value"]-plan["entry"]) for r in path[:-1]]+[net]
        sim.update(status="SIMULATED",receipt=dict(event=16,known=16,fill=fill,paid_fee=qty*fee),
                   outcome=dict(gross=gross,net=net,fill_minus_final_mark=fill-path[-1]["value"]),
                   marked_pnl=marked,sampled_drawdown=risk.sampled_decline(marked))
    return dict(known_path=path, late=late, simulation=sim)
