"""Recalculate coverage and parent validity independently of projected rows."""
from itertools import combinations
import numpy as np
from compile import LO, HI, loss_kind
def check_all(P, x):
    """Independent check from scene records: for every panel and every loss scenario, some pair of available products from different cameras and raws, with the
    viewing angle in range, must survive."""
    sc = P['sc']
    J = sc['jobs']
    avail = []
    for r, prods in enumerate(sc['products']):
        a = set()
        for s, jobs in prods:
            if all(x[j] for j in jobs) and all(J[j]['parent'] < 0 or x[J[j]['parent']] for j in jobs):
                a.add(s)
        avail.append(a)
    for s in range(sc['n']):
        seen = np.flatnonzero(sc['vis'][:, s])
        good = []
        for r1, r2 in combinations(seen, 2):
            c1, c2 = sc['raws'][r1]['cam'], sc['raws'][r2]['cam']
            if c1 == c2:
                continue
            a = sc['pos'][r1] - sc['centre'][s]
            b = sc['pos'][r2] - sc['centre'][s]
            ang = np.degrees(np.arctan2(np.linalg.norm(np.cross(a, b)), a @ b))
            if LO - 1e-9 <= ang <= HI + 1e-9:
                good.append((r1, r2, c1, c2))
        for f in P['required']:
            fc, fs = loss_kind(f)
            if not any(fc not in (c1, c2) and (avail[r1] - {fs}) and (avail[r2] - {fs})
                       for r1, r2, c1, c2 in good):
                return False
    return True

def strict_ok(I,x):
    # Use the actual selected products, every panel and every loss.
    y=I.vector(x)
    if I.P['n_infeasible']: return False
    if any(i['parent']>=0 and not y[i['parent']] for j,i in enumerate(I.P['sc']['jobs']) if y[j]):
        return False
    return check_all(I.P,y)
