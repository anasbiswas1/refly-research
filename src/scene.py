"""Synthetic surveys, new trips, image products and visibility."""
import hashlib
import numpy as np
from config import CFG, DEV_GRID, COST_SCALE
def seed_of(*parts):
    return int(hashlib.sha256('|'.join(map(str, parts)).encode()).hexdigest()[:12], 16)

CAMS, SVCS = CFG['cameras'], CFG['services']
LOSSES = [None] + list(CAMS) + list(SVCS)          # loss scenario 0 is "no further loss"
TAN_HALF = np.tan(np.radians(CFG['camera']['fov'] / 2))
COS_INC = np.cos(np.radians(CFG['camera']['max_incidence']))

def rot_z(theta):
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s, 0.], [s, c, 0.], [0., 0., 1.]])

def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)

def camera_axes(forward):
    up = np.array([0., 0., 1.]) if abs(forward[2]) < 0.99 else np.array([0., 1., 0.])
    right = unit(np.cross(forward, up))
    return right, np.cross(right, forward)

def make_scene(n_panels, concentration, retention, seed, variation=False, micro=False):
    rng = np.random.default_rng(seed)
    P, H, T, C = CFG['panel'], CFG['historic'], CFG['trips'], CFG['cost']
    nr, nc = {**DEV_GRID, **CFG['grid'], **CFG['test_grid']}[n_panels]
    theta = np.radians(rng.uniform(-P['rotate'], P['rotate']))
    R = rot_z(theta)
    # Panels in the local frame (rows along x, panels facing local south, -y), then rotated.
    ii, jj = np.meshgrid(np.arange(nr), np.arange(nc), indexing='ij')
    ii, jj = ii.ravel(), jj.ravel()
    local = np.c_[(jj - (nc - 1) / 2) * P['dx'], (ii - (nr - 1) / 2) * P['dy'], np.full(ii.size, P['z'])]
    local[:, :2] += rng.uniform(-P['jitter'], P['jitter'], (ii.size, 2))
    tilt = np.radians(P['tilt'])
    n_loc = np.array([0., -np.sin(tilt), np.cos(tilt)])
    u_loc = np.array([1., 0., 0.])
    centre = local @ R.T
    normal, u = R @ n_loc, R @ u_loc
    v = np.cross(normal, u)
    corners = centre[:, None, :] + P['half'] * (np.array([1, 1, -1, -1])[None, :, None] * u
                                                + np.array([1, -1, 1, -1])[None, :, None] * v)
    xmin, xmax = local[:, 0].min() - 1, local[:, 0].max() + 1
    ymin, ymax = local[:, 1].min() - 1, local[:, 1].max() + 1
    home = R @ np.array([0., ymin - 5., 5.])

    raws = []          # dict(cam, pos, fwd, kind, trip, svc0, retained)
    # Historic survey: each camera covered a random rectangle holding 50-80% of the farm area.
    for c in range(len(CAMS)):
        share = rng.uniform(*H['share'])
        w, h = (xmax - xmin) * np.sqrt(share), (ymax - ymin) * np.sqrt(share)
        x0, y0 = rng.uniform(xmin, xmax - w), rng.uniform(ymin, ymax - h)
        gx = np.arange(x0, x0 + w + 1e-9, H['spacing'])
        gy = np.arange(y0, y0 + h + 1e-9, H['spacing'])
        for x in gx:
            for y in gy:
                p = np.array([x, y, rng.uniform(*H['alt'])])
                p[:2] += rng.uniform(-H['jitter'], H['jitter'], 2)
                a = np.radians(rng.uniform(*H['off_nadir']))
                f = np.array([0., np.sin(a), -np.cos(a)])          # tilted toward local north
                raws.append(dict(cam=c, pos=R @ p, fwd=R @ f, kind='hist', trip=-1))
    n_hist = len(raws)
    # Existing processed product of each historic raw.
    if concentration == 'balanced':
        probs = np.full(3, 1 / 3)
    else:
        probs = np.full(3, (1 - CFG['concentrated_share']) / 2)
        probs[rng.integers(3)] = CFG['concentrated_share']
    for r in raws:
        r['svc0'] = int(rng.choice(3, p=probs))
    keep = rng.choice(n_hist, size=int(round(retention * n_hist)), replace=False)
    for k in range(n_hist):
        raws[k]['retained'] = False
    for k in keep:
        raws[int(k)]['retained'] = True

    # Candidate trips. Main catalogue: one 3-shot trip per camera per block of 2 rows x 4 panels.
    trips = []         # dict(cam, shots=[local positions], kind)
    brow, bcol = T['block']
    blocks = {}
    for k, (i, j) in enumerate(zip(ii, jj)):
        blocks.setdefault((i // brow, j // bcol), []).append(k)
    block_keys = sorted(blocks)
    bcentre = {b: local[blocks[b]].mean(axis=0) for b in block_keys}
    for b in block_keys:
        for c in range(len(CAMS)):
            back, alt = rng.uniform(*T['back']), rng.uniform(*T['alt'])
            shots = []
            # Micro test scenes: one shot per camera at a distinct lateral offset (brute-force size).
            lats = [(-1, -1 / 3, 1 / 3, 1)[c] * T['lateral']] if micro else np.linspace(-T['lateral'], T['lateral'], T['shots'])
            for lat in lats:
                p = bcentre[b] + np.array([lat, -back, 0.])
                p[:2] += rng.uniform(-T['jitter'], T['jitter'], 2)
                p[2] = alt
                shots.append((p, bcentre[b]))
            trips.append(dict(cam=c, shots=shots, kind='block'))
    if variation:
        B = CFG['band_trips']
        band_rows = sorted({b[0] for b in block_keys})
        for br in band_rows:
            cols = sorted(b[1] for b in block_keys if b[0] == br)
            for L in B['lengths']:
                for start in range(0, len(cols), L):
                    run = cols[start:start + L]
                    if len(run) < 2:
                        continue
                    for c in range(len(CAMS)):
                        back, alt = rng.uniform(*T['back']), rng.uniform(*T['alt'])
                        shots = []
                        for bc in run:
                            for lat in np.linspace(-B['lateral'], B['lateral'], B['shots_per_block']):
                                p = bcentre[(br, bc)] + np.array([lat, -back, 0.])
                                p[:2] += rng.uniform(-T['jitter'], T['jitter'], 2)
                                p[2] = alt
                                shots.append((p, bcentre[(br, bc)]))
                        trips.append(dict(cam=c, shots=shots, kind=f'band{L}'))

    jobs = []          # dict(kind, cost (hundredths), raw, svc, parent)
    dispatch = C['variation_dispatch'] if variation else C['dispatch']
    for t, tr in enumerate(trips):
        route = [R @ np.array([0., ymin - 5., 5.])] + [R @ p for p, _ in tr['shots']] + [home]
        length = float(sum(np.linalg.norm(b - a) for a, b in zip(route[:-1], route[1:])))
        cost = dispatch + C['per_m'] * length + C['per_shot'] * len(tr['shots'])
        tr['job'] = len(jobs)
        jobs.append(dict(kind='trip', cost=int(round(COST_SCALE * cost)), raw=-1, svc=-1, parent=-1, trip=t))
        for p, target in tr['shots']:
            fwd = unit(R @ (target - p))
            raws.append(dict(cam=tr['cam'], pos=R @ p, fwd=fwd, kind='new', trip=t, svc0=-1, retained=False))
    fee_of = dict(zip(range(3), rng.permutation(C['fees'])))
    products = []      # per raw: list of (svc, jobs tuple)
    for r_id, r in enumerate(raws):
        prods = []
        if r['kind'] == 'hist':
            prods.append((r['svc0'], ()))
            if r['retained']:
                for s in range(3):
                    if s != r['svc0']:
                        prods.append((s, (len(jobs),)))
                        jobs.append(dict(kind='proc', cost=int(round(COST_SCALE * fee_of[s])), raw=r_id, svc=s, parent=-1, trip=-1))
        else:
            tj = trips[r['trip']]['job']
            for s in range(3):
                prods.append((s, (tj, len(jobs))))
                jobs.append(dict(kind='proc', cost=int(round(COST_SCALE * fee_of[s])), raw=r_id, svc=s, parent=tj, trip=-1))
        products.append(prods)

    # Visibility of every panel from every raw: all four corners in frame, range and incidence limits.
    pos = np.array([r['pos'] for r in raws])
    vis = np.zeros((len(raws), centre.shape[0]), bool)
    for k, r in enumerate(raws):
        right, up = camera_axes(r['fwd'])
        d = corners - r['pos']
        zc, xc, yc = d @ r['fwd'], d @ right, d @ up
        frame = ((zc > 0) & (np.abs(xc) <= TAN_HALF * zc) & (np.abs(yc) <= TAN_HALF * zc)).all(axis=1)
        to_cam = r['pos'] - centre
        dist = np.linalg.norm(to_cam, axis=1)
        inc_ok = (to_cam @ normal) / dist >= COS_INC
        vis[k] = frame & (dist <= CFG['camera']['max_range']) & inc_ok
    return dict(n=centre.shape[0], centre=centre, normal=normal, raws=raws, pos=pos, trips=trips,
                jobs=jobs, products=products, vis=vis, n_hist=n_hist, fee_of=fee_of, variation=variation)
