"""Test replay and route feasibility, then price shared processing jobs."""
from functools import lru_cache
from collections import Counter, defaultdict
from itertools import combinations
import numpy as np
from config import DEFAULT_NODE_CAP, PRICE_CAP
# An option has a set of required trips and a set of processing jobs.
# All prerequisites are explicit. Every tuple is a distinct conjunction.
def bits(m):
    while m:
        bit=m & -m
        yield bit.bit_length()-1
        m ^= bit

def mask(ids):
    m=0
    for j in ids: m |= 1<<int(j)
    return m

def minimal_options(options):
    keep=set()
    for m in sorted(set(options),key=lambda m:(m.bit_count(),m)):
        if m==0: return (0,)
        # A raw pair requires at most two additional processing jobs.
        if m.bit_count()==2 and any((1<<i) in keep for i in bits(m)): continue
        keep.add(m)
    return tuple(sorted(keep))

class RepairIndex:
    def __init__(self,P):
        if P['n_infeasible']:
            raise ValueError('STRUCTURAL_INFEASIBILITY: preserve every original obligation')
        self.P=P
        self.fee=list(map(int,P['fee']))
        self.trips=mask(t['job'] for t in P['sc']['trips'])
        self.child={t:1<<t for t in bits(self.trips)}
        for j,job in enumerate(P['sc']['jobs']):
            if job['parent']>=0:
                self.child[job['parent']] |= 1<<j
        # For every row index by the trips required for a supporting image pair.
        self.rows=[]
        for row in P['rows']:
            groups=defaultdict(list)
            for b in row:
                m=mask(b)
                groups[m & self.trips].append(m & ~self.trips)
            self.rows.append({g:tuple(v) for g,v in groups.items()})
        self.allrows=(1<<len(self.rows))-1

    def cost(self,m):
        return sum(self.fee[j] for j in bits(m))

    def vector(self,m):
        x=np.zeros(len(self.fee),bool)
        x[list(bits(m))]=True
        return x

    def deletion(self,D):
        return mask(j for t in D for j in bits(self.child[t]))

    def deficits(self,keep):
        # Re-evaluate which rows the retained products already cover.
        return [i for i,row in enumerate(self.rows)
                if not any(g & ~keep==0 and any(b & ~keep==0 for b in bs)
                           for g,bs in row.items())]

    def project(self,keep,banned=0,missing=None):
        # Route 0 denotes no new trip. Route 1<<t denotes adding job t.
        # banned also permits failed processing jobs. Ban an entire trip with its children.
        assert not keep & banned
        if missing is None: missing=self.deficits(keep)
        allowed=self.trips & ~(keep|banned)
        common=allowed
        none=True
        choices=[]
        for i in missing:
            parts=defaultdict(list)
            for g,procs in self.rows[i].items():
                extra=g & ~keep
                if extra & banned or extra.bit_count()>1: continue
                useful=[p & ~keep for p in procs if not p & banned]
                if useful: parts[extra].extend(useful)
            if 0 not in parts:
                none=False
                common &= sum(parts.keys())
                if not common: return [],False,0
            choices.append(parts)
        return choices,none,common

    def conditional(self,parts,t):
        out=set()
        for r in parts:
            opt=list(r.get(0,()))
            if t: opt.extend(r.get(t,()))
            if not opt: return None
            row=minimal_options(opt)
            if row!=(0,): out.add(row)
        return tuple(sorted(out,key=lambda r:(len(r),r)))

def processing_search(rows,fee,cap=DEFAULT_NODE_CAP,cutoff=None):
    # Solve the fixed-trip processing problem by branching on residual bundles.
    # A feasible greedy seed always survives a node cap. The cutoff seeks strict improvement.
    @lru_cache(None)
    def cost(m): return sum(fee[j] for j in bits(m))
    def reduced(x):
        return {minimal_options(b & ~x for b in r) for r in rows if not any(b & ~x==0 for b in r)}
    x=0
    while True:
        left=reduced(x)
        if not left: break
        covers=defaultdict(int)
        for k,r in enumerate(sorted(left)):
            for b in r: covers[b] |= 1<<k
        def score(b):
            gain=covers[b]
            for j in bits(b): gain |= covers.get(1<<j,0)
            return (cost(b)/gain.bit_count(),cost(b),b)
        x |= min(covers,key=score)
    for j in sorted(bits(x),key=lambda j:(-fee[j],j)):
        if not reduced(x ^ (1<<j)): x ^= 1<<j
    best=x
    limit=min(cutoff,cost(x)) if cutoff is not None else cost(x)
    nodes=0
    complete=True
    seen=set()
    def visit(m):
        nonlocal best,limit,nodes,complete
        if cost(m)>=limit or m in seen: return
        if cap is not None and nodes>=cap:
            complete=False
            return
        seen.add(m)
        nodes+=1
        left=reduced(m)
        if not left:
            limit=cost(m); best=m
            return
        items=[]
        for row in left:
            support=0
            for b in row: support |= b
            items.append((min(cost(b) for b in row),support,row))
        used=0; lb=0
        for v,s,r in sorted(items,reverse=True):
            if s & used==0:
                used |= s; lb+=v
        if cost(m)+lb>=limit: return
        pivot=min(items,key=lambda a:(len(a[2]),-a[0],a[2]))[2]
        for b in sorted(pivot,key=lambda b:(cost(b),b)):
            visit(m|b)
            if not complete: return
    visit(0)
    return best,complete,nodes

def repair(I,keep,banned=0,cap=DEFAULT_NODE_CAP,ceiling=None,missing=None,screen=True):
    # With a ceiling, the question is whether any repair below that price exists.
    # The returned flag certifies the best within this restriction only.
    if screen:
        parts,no_trip,common=I.project(keep,banned,missing)
    else:
        parts,no_trip,common=[],False,0
    allowed=I.trips & ~(keep|banned)
    routes=[0]+[1<<t for t in bits(allowed)]
    feasible=int(no_trip)+common.bit_count() if screen else 0
    stats=Counter(candidates=len(routes),eligible=feasible,queries=1)
    if screen: routes=([0] if no_trip else [])+[1<<t for t in bits(common)]
    best=None; best_value=float('inf') if ceiling is None else ceiling
    certified=True
    for t in sorted(routes,key=lambda t:(I.cost(t),t)):
        if I.cost(t)>=best_value: continue
        if not screen:
            # Direct scan, without the intersection screen. Rebuild each row independently.
            rr=I.deficits(keep) if missing is None else missing
            groups=set()
            for i in rr:
                b=minimal_options(p & ~keep for g,ls in I.rows[i].items()
                    if not g & ~(keep|t) for p in ls if not p & banned)
                if not b: break
                if b!=(0,): groups.add(b)
            else:
                rows=tuple(sorted(groups,key=lambda r:(len(r),r)))
                b=True
            if not b: continue
            stats["eligible"]+=1
        else: rows=I.conditional(parts,t)
        assert rows is not None
        stats['priced']+=1
        jobs,ok,nodes=processing_search(rows,I.fee,cap,best_value-I.cost(t))
        stats['nodes']+=nodes
        if not ok:
            stats['capped']+=1; certified=False
        if I.cost(t|jobs)<best_value:
            best=t|jobs; best_value=I.cost(best)
    return best,certified,stats

def obstruction(I,keep,banned=0):
    # Inclusion-minimal obstruction. This is only a proof within the specified catalogue.
    allopts=(I.trips & ~(keep|banned)) | (1<<len(I.fee))
    constraints={}
    for i in I.deficits(keep):
        pieces,no,options=I.project(keep,banned,[i])
        if not no: constraints[i]=options
    def common(q):
        m=allopts
        for i in q: m &= constraints[i]
        return m
    if common(constraints): return None
    chosen=list(constraints)
    for i in list(chosen):
        if not common(j for j in chosen if j!=i): chosen.remove(i)
    return [(I.P['row_key'][i],list(bits(constraints[i]))) for i in chosen]

def route_frontier(I,keep,banned=0):
    # Exact projection for the EXISTENCE of a repair with at most two distinct new trips.
    # Positive job prices do not affect structural feasibility.
    free=I.trips & ~(keep|banned)
    rules=[]; parts=[]
    for i in I.deficits(keep):
        group=defaultdict(list)
        for g,procs in I.rows[i].items():
            if g & banned: continue
            for p in procs:
                if not p & banned:
                    group[g & ~keep].append(p & ~keep)
        parts.append(group)
        if 0 in group: continue
        single=0; partners=defaultdict(int)
        for m in group:
            if m.bit_count()==1: single |= m
            elif m.bit_count()==2:
                a=m & -m; b=m^a
                partners[a] |= b; partners[b] |= a
            else: raise ValueError('Unexpected number of parent trips')
        rules.append((single,dict(partners)))
    routes=[] if rules else [0]
    alone=free
    for s,_ in rules: alone &= s
    routes += [1<<j for j in bits(alone)]
    for j in bits(free):
        a=1<<j
        candidate=free & ~((a<<1)-1)  # larger IDs only
        for s,link in rules:
            if not (a & s): candidate &= s | link.get(a,0)
            if not candidate: break
        routes += [a | (1<<k) for k in bits(candidate)]
    return parts,routes

def price_routes(I,parts,routes,cap=PRICE_CAP):
    best=None; price=float('inf'); closed=True; count=0
    for t in sorted(routes,key=lambda m:(I.cost(m),m)):
        if I.cost(t)>=price: break
        count+=1; rows=set()
        # Keep all column groups whose trip prerequisites fit, including replay.
        for g in parts:
            row=minimal_options(b for trips,opts in g.items() if not trips & ~t for b in opts)
            assert row
            if row!=(0,): rows.add(row)
        add,done,_=processing_search(tuple(rows),I.fee,cap,price-I.cost(t))
        if not done: closed=False
        if I.cost(t|add)<price:
            price=I.cost(t|add); best=t|add
    return best,closed,count

def row_scan(I,K,B):
    # Independent orientation of the bitsets. Each bit means a row, not a flight.
    cover=defaultdict(int)
    free=I.trips & ~(K|B)
    wanted=0
    for i,row in enumerate(I.rows):
        wanted |= 1<<i
        for g,procs in row.items():
            if not g & B and any(not (p & B) for p in procs):
                cover[g & ~K] |= 1<<i
    choices=[0] if cover[0]==wanted else []
    flags=[1<<j for j in bits(free)]
    choices += [a for a in flags if cover[0]|cover[a]==wanted]
    for a,b in combinations(flags,2):
        if cover[0]|cover[a]|cover[b]|cover.get(a|b,0)==wanted:
            choices.append(a|b)
    return choices
