"""Independent raw-pair formulation. The default cap is unchanged from v2."""
from itertools import combinations
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import coo_matrix
import config as C
from scene import LOSSES
from compile import LO, HI, loss_kind
from repair import bits, mask
from verify import check_all
from agent import lost_jobs
from exchange import paired_panel
def direct_milp(sc,f,keep,banned,seconds=C.REFERENCE_SECONDS,flight_limit=C.MAX_NEW_FLIGHTS):
    J=sc['jobs']; n=len(J)
    cost=[int(j['cost']) for j in J]
    weight=1+sum(cost)
    obj=[0 if keep>>j&1 else cost[j]+weight*(jb['kind']=='trip') for j,jb in enumerate(J)]
    lower=[int(keep>>j&1) for j in range(n)]
    upper=[1-int(banned>>j&1) for j in range(n)]
    trip=[j for j,q in enumerate(J) if q['kind']=='trip' and not keep>>j&1]
    I=[]; H=[]; V=[]; rhs=[]
    def row(terms,v):
        for j,a in terms: I.append(len(rhs));H.append(j);V.append(a)
        rhs.append(v)
    def add():
        lower.append(0); upper.append(1); obj.append(0)
        return len(obj)-1
    row([(j,1) for j in trip],flight_limit)
    for j,q in enumerate(J):
        if q['parent']>=0: row([(j,1),(q['parent'],-1)],0)
    # Each available raw needs one surviving derivative. Count no additional processing
    # if a valid original product already exists. All geometric pairs are built afresh.
    fc,fs=loss_kind(f); raw={}
    for j,prods in enumerate(sc['products']):
        if sc['raws'][j]['cam']==fc: continue
        good=[jobs for svc,jobs in prods if svc!=fs and all(not banned>>i&1 for i in jobs)]
        if not good: continue
        raw[j]=add()
        if () not in good: row([(raw[j],1)]+[(b[-1],-1) for b in good],0)
    pairs={}
    for s,pos in enumerate(sc['centre']):
        use=[]
        for a,b in combinations([j for j in raw if sc['vis'][j,s]],2):
            if sc['raws'][a]['cam']==sc['raws'][b]['cam']: continue
            u=sc['pos'][a]-pos; v=sc['pos'][b]-pos
            angle=np.degrees(np.arctan2(np.linalg.norm(np.cross(u,v)),u@v))
            if not LO-1e-9<=angle<=HI+1e-9: continue
            if (a,b) not in pairs:
                y=add(); pairs[a,b]=y
                row([(y,1),(raw[a],-1)],0);row([(y,1),(raw[b],-1)],0)
            use.append(pairs[a,b])
        if not use: return {'mip_status':'infeasible','mip_reason':'empty geometric row'}
        row([(j,-1) for j in use],-1)
    A=coo_matrix((V,(I,H)),shape=(len(rhs),len(obj))).tocsr()
    ans=milp(obj,integrality=[1]*n+[0]*(len(obj)-n),
             constraints=LinearConstraint(A,-np.inf,rhs),bounds=Bounds(lower,upper),
             options={'time_limit':seconds,'mip_rel_gap':0.0})
    rec={'mip_status':{0:'optimal',2:'infeasible',1:'limit'}.get(ans.status,'unresolved')}
    if ans.x is not None:
        approved=mask(np.flatnonzero(ans.x[:n]>.5))
        dx=approved & ~keep
        assert approved & keep ==keep and not approved & banned
        assert check_all({'sc':sc,'required':[f]},np.array([bool(approved>>j &1) for j in range(n)]))
        flights=sum((dx>>t)&1 for t in trip)
        paid=sum(cost[j] for j in bits(dx))
        assert flights<=flight_limit and abs(ans.fun-(weight*flights+paid))<1e-4
        rec.update(mip_trips=flights,mip_cost=paid,mip_jobs=list(bits(dx)))
    return rec

def crosscheck(i,records,extensions):
    sc=paired_panel(i,True,C.DEV_DISPATCH)[0]['sc']
    out=[]
    for entry in records:
        if 'initial_jobs' not in entry: continue
        r=entry if entry['status']!='one flight insufficient' else next(v for v in extensions if v['source']==entry['source'])
        f=LOSSES.index(r['source']); blocked=lost_jobs(sc,f)
        keep=mask(entry['initial_jobs']) & ~blocked
        current=direct_milp(sc,f,keep,blocked)
        trips={'already valid':0,'processing only':0,'one flight':1,'two flights':2}.get(r['status'])
        cost=r.get('extra_cost')
        if current['mip_status']=='infeasible': assert trips is None
        if current['mip_status']=='optimal':
            assert trips==current['mip_trips'] and cost>=current['mip_cost']
            if r.get('exact'): assert cost==current['mip_cost']
        out.append(dict(farm=i,source=r['source'],result=r['status'],trips=trips,cost=cost,**current))
    return out
