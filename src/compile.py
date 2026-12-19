"""Build one obligation for every requested panel and loss."""
from itertools import combinations
import numpy as np
from config import CFG
from scene import CAMS, SVCS, LOSSES, unit
LO, HI = CFG['pair_angle']
N_LOSS = len(LOSSES)

def loss_kind(f):
    # Returns (camera index or None, service index or None) removed by loss scenario f.
    if f == 0:
        return None, None
    if f <= len(CAMS):
        return f - 1, None
    return None, f - 1 - len(CAMS)

def undominated(bundles):
    keep = set()
    for b in sorted(set(bundles), key=len):
        if b in keep:
            continue
        if any(sub in keep for k in range(len(b)) for sub in combinations(b, k)):
            continue
        keep.add(b)
    return sorted(keep)

def compile_scene(sc,required=None):
    required=tuple(range(N_LOSS)) if required is None else tuple(required)
    assert required and set(required)<=set(range(N_LOSS))
    raws, prods = sc['raws'], sc['products']
    cam = np.array([r['cam'] for r in raws])
    pair_ids, pair_list, site_pairs = {}, [], []
    for s in range(sc['n']):
        seen = np.flatnonzero(sc['vis'][:, s])
        rays = unit(sc['pos'][seen] - sc['centre'][s])
        cosang = np.clip(rays @ rays.T, -1, 1)
        ang = np.degrees(np.arccos(cosang))
        sp = []
        for a, b in combinations(range(len(seen)), 2):
            r1, r2 = int(seen[a]), int(seen[b])
            if cam[r1] == cam[r2] or not (LO <= ang[a, b] <= HI):
                continue
            key = (r1, r2)
            if key not in pair_ids:
                pair_ids[key] = len(pair_list)
                pair_list.append(key)
            sp.append(pair_ids[key])
        site_pairs.append(sp)
    rows, trivial, infeasible = [], 0, 0
    impossible = set()
    row_key = []
    for s in range(sc['n']):
        for f in required:
            fc, fs = loss_kind(f)
            bundles, done = [], False
            for pid in site_pairs[s]:
                r1, r2 = pair_list[pid]
                if fc is not None and fc in (cam[r1], cam[r2]):
                    continue
                for s1, j1 in prods[r1]:
                    if s1 == fs:
                        continue
                    for s2, j2 in prods[r2]:
                        if s2 == fs:
                            continue
                        b = tuple(sorted(set(j1) | set(j2)))
                        if not b:
                            done = True
                            break
                        bundles.append(b)
                    if done:
                        break
                if done:
                    break
            if done:
                trivial += 1
                continue
            if not bundles:
                # Preserve this failure. All solvers must stop if any required row is impossible.
                infeasible += 1
                impossible.add((s, f))
                continue
            row_key.append((s, f))
            rows.append(undominated(bundles))
    fee = np.array([j['cost'] for j in sc['jobs']], dtype=np.int64)
    E = sum(len(r) for r in rows)
    ent = np.full((E, 4), -1, dtype=np.int64)
    erow = np.empty(E, dtype=np.int64)
    k = 0
    for i, r in enumerate(rows):
        for b in r:
            ent[k, :len(b)] = b
            erow[k] = i
            k += 1
    return dict(sc=sc, cam=cam, pair_list=pair_list, site_pairs=site_pairs, row_key=row_key, rows=rows,
                ent=ent, erow=erow, fee=fee, n_trivial=trivial, n_infeasible=infeasible,
                impossible=impossible,required=required)
