"""One dispatch at a time, with a versioned registry and checked receipts."""
from itertools import product
import numpy as np
import config as C
from scene import seed_of, LOSSES
from baselines import blocked_for
from agent import lost_jobs, digest
from repair import bits, mask
from pilot_methods import pairs
from pilot_scene import verify_plan
from execution_planner import plan


def occluded(sc, paid, height):
    # Screen across the local x=0 aisle. Captures that predate it are unchanged.
    rot = sc["rotation"]
    p = sc["pos"] @ rot
    u = rot[:,0]
    v = np.cross(sc["normal"],u)
    new = np.array([r["kind"]=="new" and not (paid >> sc["trips"][r["trip"]]["job"] & 1)
                    for r in sc["raws"]],dtype=bool)
    blocked = np.zeros_like(sc["vis"])
    for a,b in product((-1,1),repeat=2):
        corners = (sc["centre"] + C.CFG["panel"]["half"]*(a*u+b*v)) @ rot
        x, target = p[:,0,None], corners[None,:,0]
        opposite = (x*target < 0)
        t = np.divide(x,x-target,where=opposite,out=np.zeros_like(blocked,dtype=float))
        z = p[:,2,None] + t*(corners[None,:,2]-p[:,2,None])
        blocked |= new[:,None] & opposite & (z>=0) & (z<=height)
    vis = sc["vis"] & ~blocked
    assert np.array_equal(vis[~new], sc["vis"][~new])
    assert np.array_equal(vis, sc["check_vis"] & ~blocked)
    return dict(sc,vis=vis,check_vis=vis.copy())


def pair_index(sc):
    # Rebuild from checked corner visibility and independent angle calculations.
    usable = np.ones(len(sc["raws"]),bool)
    rows = [(panel,x,y) for panel in range(sc["n"])
            for x,y in pairs(sc,panel,usable,True)]
    return np.asarray(rows,dtype=np.int32).reshape(-1,3).T


def ready(sc, jobs, keep):
    # Finish any available processing before sending another flight.
    def rank(i):
        q = sc["jobs"][i]
        return (q["kind"]=="trip",q["cost"],i)
    allowed = [i for i in jobs if sc["jobs"][i]["parent"]<0 or keep>>sc["jobs"][i]["parent"]&1]
    assert allowed, "No ready action in a proposed plan"
    return min(allowed,key=rank)


def draw(seed, source, stream, *key):
    # seed_of gives a 48-bit integer. No policy name or local step counter enters the key.
    return seed_of(seed,source,stream,*key)/(1<<48)


def second_service(seed, source, stream):
    other = [x for x in C.SERVICES if x!=source]
    return other[int(draw(seed,source,stream,"second")*len(other))]


def succeeded(seed, source, stream, scenario, j, job, attempt=1):
    if scenario=="outage" and job["kind"]=="proc":
        # Perfect within-service correlation during one episode, same marginal rate.
        return draw(seed,source,stream,"service",job["svc"]) < C.P4_PROCESS_SUCCESS
    p = C.P4_TRIP_SUCCESS if job["kind"]=="trip" else C.P4_PROCESS_SUCCESS
    return draw(seed,source,stream,"job",j,attempt)<p


def ticket(sc, episode, version, j):
    job = sc["jobs"][j]
    trip = job["kind"]=="trip"
    source = sc["trips"][job["trip"]] if trip else sc["raws"][job["raw"]]
    return dict(episode=episode,version=version,job=j,kind=job["kind"],attempt=1,
                identity=source["uid"],camera=int(source["cam"]),parent=int(job["parent"]),
                service=int(job["svc"]),cost100=int(job["cost"]))


def accept(sc, receipt, issued, version, keep, banned, attempted, remaining):
    # A receipt can add evidence only for its previously authorised action.
    j = issued["job"]
    assert 0<=j<len(sc["jobs"])
    assert issued==ticket(sc,issued["episode"],version,j), "Stale or invalid dispatch"
    assert type(receipt.get("ok")) is bool
    assert receipt==dict(issued,ok=receipt["ok"]), "Receipt does not match its dispatch"
    assert not ((keep | banned | attempted)>>j & 1), "Repeated or blocked job"
    job = sc["jobs"][j]
    if job["kind"]=="trip":
        assert remaining>0
        remaining -= 1
    else:
        assert job["parent"]<0 or keep>>job["parent"]&1, "Missing successful flight"
    if receipt["ok"]:
        keep |= 1<<j
    else:
        banned |= 1<<j
        if job["kind"]=="trip":
            banned |= mask(i for i,q in enumerate(sc["jobs"]) if q["parent"]==j)
    assert not (keep & banned)
    return keep,banned,remaining


class World:
    """Memoize only deterministic answers on identical public states of one farm."""
    def __init__(self, sc, paid, height):
        self.paid = paid
        self.maps = {False:sc, True:occluded(sc,paid,height)}
        self.removed = int((sc["vis"] & ~self.maps[True]["vis"]).sum())
        self.links = {k:pair_index(v) for k,v in self.maps.items()}
        self.loss = {s:lost_jobs(sc,LOSSES.index(s)) for s in C.SERVICES}
        self.views, self.cover, self.plans, self.checked = {}, {}, {}, set()

    def view(self, key):
        if key not in self.views:
            screen, withdrawn = key
            original = self.maps[screen]
            gone = {C.SERVICES.index(k) for k in withdrawn}
            # Strip free historic products as well as paid derivatives.
            prods = [[(s,b) for s,b in choices if s not in gone] for choices in original["products"]]
            self.views[key] = dict(original, products=prods)
        return self.views[key]

    def missing(self,key,keep):
        if (key,keep) not in self.cover:
            sc = self.view(key)
            active = np.array([any(not bundle for _,bundle in x) for x in sc["products"]])
            for j in bits(keep):
                q = sc["jobs"][j]
                if q["kind"]=="proc":
                    assert C.SERVICES[q["svc"]] not in key[1]
                    assert q["parent"]<0 or keep>>q["parent"]&1
                    active[q["raw"]] = True
            panel,x,y = self.links[key[0]]
            count = np.bincount(panel[active[x]&active[y]],minlength=sc["n"])
            self.cover[key,keep] = int((count==0).sum())
        return self.cover[key,keep]

    def terminal(self,key,keep,done):
        k = (key,keep)
        assert done == (self.missing(key,keep)==0)
        if k not in self.checked:
            assert bool(verify_plan(self.view(key),LOSSES.index(key[1][0]),keep))==done
            self.checked.add(k)

    def proposal(self,key,keep,banned,left,method):
        k = key,keep,banned,left,method
        if k not in self.plans:
            self.plans[k] = plan(self.view(key),LOSSES.index(key[1][0]),keep,banned,left,method)
        return self.plans[k]


def initial(world, source, method, screen):
    key = (screen,(source,))
    loss = world.loss[source]
    keep = world.paid & ~loss
    # Replay permissions are always relative to the original paid mission.
    banned = blocked_for(world.maps[screen],world.paid,loss,method)
    assert not keep & banned
    return key,keep,banned


def episode(world, task, seed):
    method,source,stream,scenario = (task[k] for k in ("method","source","stream","scenario"))
    receipts, choices = [], []
    row = dict(**task,flights=0,processing=0,failed_trips=0,failed_processing=0,
               cost100=0,replans=0,changed=False,complete=False,affected=None)
    if world is None:
        return dict(row=dict(row,status="start_failure"),receipts=[],choices=[],final=None)
    key,keep,banned = initial(world,source,method,scenario=="occluder")
    row["affected"] = bool(world.missing(key,keep))
    left, tried, queue = C.MAX_NEW_FLIGHTS,0,[]
    while True:
        sc,version = world.view(key),len(key[1])
        gap = world.missing(key,keep)
        if gap==0:
            status = "complete"
            break
        if len(receipts)>=len(sc["jobs"]):
            status = "action_limit"
            break
        if not queue:
            proposal = world.proposal(key,keep,banned,left,method)
            choices.append(dict(**proposal,step=len(receipts),version=version,missing=gap,left=left))
            if proposal["jobs"] is None:
                status = proposal["status"]
                break
            queue = proposal["jobs"].copy()
            assert queue and len(set(queue))==len(queue)
        j = ready(sc,queue,keep)
        assert len(key[1])==version and not (keep|banned|tried)>>j&1
        job = sc["jobs"][j]
        assert job["kind"]!="trip" or left>0
        issued = ticket(sc,task["uid"],version,j)
        # Reveal only this outcome, after choosing the next job.
        receipt = dict(issued,ok=succeeded(seed,source,stream,scenario,j,job))
        keep,banned,left = accept(sc,receipt,issued,version,keep,banned,tried,left)
        tried |= 1<<j
        trip = job["kind"]=="trip"
        row["flights" if trip else "processing"] += 1
        row["cost100"] += job["cost"]
        queue.remove(j)
        if not receipt["ok"]:
            row["failed_trips" if trip else "failed_processing"] += 1
            queue = []
        # The first validly issued receipt is settled at version one. The next
        # registry snapshot is read before checking completion or dispatching again.
        if scenario=="registry" and not receipts:
            other = second_service(seed,source,stream)
            key = key[0],(source,other)
            banned |= world.loss[other]
            keep &= ~world.loss[other]
            row["changed"] = True
            queue = []
        receipts.append(dict(**receipt,checked_version=len(key[1]),missing=world.missing(key,keep)))
    row.update(status=status,complete=status=="complete",replans=max(len(choices)-1,0))
    world.terminal(key,keep,row["complete"])
    assert left==C.MAX_NEW_FLIGHTS-row["flights"] and not keep & banned
    final = dict(kept=hex(keep),blocked=hex(banned),withdrawn=list(key[1]),missing=gap,left=left)
    return dict(row=row,receipts=receipts,choices=choices,final=final)
