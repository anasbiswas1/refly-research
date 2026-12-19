"""Replay a recorded episode from its original paid mission."""
import config as C
import execution_events as E
from agent import digest
from repair import mask, bits


def replay(world, task, seed, record):
    """Rebuild permissions, work and charges from the ordered receipts."""
    def require(ok, message):
        if not ok:
            raise ValueError(f"{task['uid']} / {message}")

    def same(actual, expected, label):
        require(digest(actual)==digest(expected),label)

    require(set(record)=={"row","receipts","choices","final"},"Invalid episode fields")
    receipts, choices = record["receipts"], record["choices"]
    row = dict(**task,flights=0,processing=0,failed_trips=0,failed_processing=0,
               cost100=0,replans=0,changed=False,complete=False,affected=None)
    if world is None:
        same(record,dict(row=dict(row,status="start_failure"),receipts=[],choices=[],final=None),
             "Action recorded without a valid start")
        return True
    source,stream,scenario,method = (task[k] for k in ("source","stream","scenario","method"))
    screen = scenario=="occluder"
    jobs = world.maps[screen]["jobs"]
    revoked = (source,)
    paid = set(bits(world.paid))
    held = paid.difference(bits(world.loss[source]))
    blocked = set(bits(world.loss[source]))
    if method in ("b","c"):
        for i,q in enumerate(jobs):
            if i not in paid and q["kind"]=="proc":
                if q["parent"]<0 or (method=="c" and q["parent"] in paid):
                    blocked.add(i)
    seen, pending = set(), set()
    gap = world.missing((screen,revoked),mask(held))
    row["affected"] = bool(gap)
    count, status = 0, None
    for step in range(len(receipts)+1):
        key = screen,revoked
        left = C.MAX_NEW_FLIGHTS-row["flights"]
        require(left>=0 and not held & blocked,"Invalid evidence or overspent budget")
        if gap==0:
            status = "complete"
            break
        if step==len(jobs):
            status = "action_limit"
            break
        if not pending:
            require(count<len(choices),"Missing decision")
            p = world.proposal(key,mask(held),mask(blocked),left,method)
            same(choices[count],dict(**p,step=step,version=len(revoked),missing=gap,left=left),
                 "Decision inconsistent with available evidence")
            count += 1
            if p["jobs"] is None:
                status = p["status"]
                require(status in ("empty_panel","over_budget","greedy_refusal"),"Bad refusal")
                break
            pending = set(p["jobs"])
            require(len(pending)==len(p["jobs"]) and not pending & (seen|held|blocked),"Illegal plan")
            require(sum(jobs[i]["kind"]=="trip" for i in pending)<=left,"Over-budget plan")
            require(sum(jobs[i]["cost"] for i in pending)==p["cost100"],"Incorrect plan price")
            require(world.missing(key,mask(held|pending))==0,"Proposed plan misses a panel")
        require(step<len(receipts),"Missing receipt")
        ready = [(jobs[i]["kind"]=="trip",jobs[i]["cost"],i) for i in pending
                 if jobs[i]["parent"]<0 or jobs[i]["parent"] in held]
        require(ready,"No authorised action")
        trip,fee,j = min(ready)
        require(j not in seen|held|blocked and (not trip or left>0),"Invalid dispatch")
        if not trip:
            require(C.SERVICES[jobs[j]["svc"]] not in revoked,"Service already withdrawn")
        issued = E.ticket(world.view(key),task["uid"],len(revoked),j)
        ok = E.succeeded(seed,source,stream,scenario,j,jobs[j])
        pending.remove(j)
        seen.add(j)
        row["cost100"] += fee
        row["flights" if trip else "processing"] += 1
        if ok:
            held.add(j)
        else:
            blocked.add(j)
            row["failed_trips" if trip else "failed_processing"] += 1
            if trip:
                blocked.update(i for i,q in enumerate(jobs) if q["parent"]==j)
            pending.clear()
        if scenario=="registry" and step==0:
            second = E.second_service(seed,source,stream)
            revoked += (second,)
            blocked.update(bits(world.loss[second]))
            held.difference_update(blocked)
            pending.clear()
            row["changed"] = True
        gap = world.missing((screen,revoked),mask(held))
        same(receipts[step],dict(**issued,ok=ok,checked_version=len(revoked),missing=gap),
             f"Incorrect or stale receipt at step {step}")
    require(status is not None and count==len(choices) and step==len(receipts),"Extra records")
    row.update(status=status,complete=status=="complete",replans=max(0,count-1))
    same(record["row"],row,"Incorrect totals or stop reason")
    same(record["final"],dict(kept=hex(mask(held)),blocked=hex(mask(blocked)),
         withdrawn=list(revoked),missing=gap,left=left),"Incorrect final evidence")
    world.terminal((screen,revoked),mask(held),row["complete"])
    return True
