"""Fixed-customer policy comparison on the existing conservative acoustic grid.

This is an experimental model adapter, not a proposed new optimizer.
"""
from pathlib import Path
import sys, math, time, warnings
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import coo_matrix

BASE = Path(__file__).resolve().parent
CITY = BASE.parent
sys.path.insert(0, str(CITY))
sys.path.insert(0, str(CITY / 'presolve'))
import stress_core as core
import algorithm as screening

# Predeclared operational choices; every phase is optimized, not selected post hoc.
BATCH_LIBRARY = [(period, width, phase) for period in (120, 180, 300)
                 for width in (30, 60) for phase in range(0, period, 30)]


def subset(data, indices, instance, fleet):
    keep = list(map(int, indices)); inverse = {k: i for i, k in enumerate(keep)}
    opts = [data['opts'][k] for k in keep]
    E = data['energies'][:, :, keep]
    resources = {r: [inverse[k] for k in ks if k in inverse] for r, ks in data['resources'].items()}
    resources = {r: ks for r, ks in resources.items() if ks}
    env = []
    for j in range(instance['n']):
        ks = [k for k, o in enumerate(opts) if o['job'] == j]
        env.append(E[:, :, ks].max(axis=2) if ks else np.zeros(E.shape[:2]))
    upper = np.sort(np.stack(env, axis=2), axis=2)[:, :, -fleet:].sum(axis=2)
    return dict(opts=opts, resources=resources, energies=E, upper=upper)


def minimum_routes(master, instance):
    # Route choice precedes scheduling and is independent of q and outcomes.
    return {j: min(range(len(master['routes'][str(job['destination_node'])])),
                   key=lambda k: (master['routes'][str(job['destination_node'])][k]['exposure_upper'],
                                  master['routes'][str(job['destination_node'])][k]['flight_seconds'], k))
            for j, job in enumerate(instance['jobs'])}


def policy_valid(master, instance, data, chosen, A, policy, q, time_cap=None, full=True):
    opts = [data['opts'][k] for k in chosen]
    jobs = [o['job'] for o in opts]
    if len(jobs) != len(set(jobs)) or not set(jobs) <= set(A): return False
    if full and set(jobs) != set(A): return False
    if policy == 'route_first':
        routes = minimum_routes(master, instance)
        if any(o['route'] != routes[o['job']] for o in opts): return False
    if policy == 'batch' and not any(all((o['departure']-p) % L < w for o in opts)
                                     for L, w, p in BATCH_LIBRARY): return False
    if time_cap is not None and sum(o['latency'] for o in opts) > time_cap + 1e-5: return False
    # Faster independent prefix check for the padded rolling requirement.
    if not core.valid(master, instance, data, chosen, 'joint', 0): return False
    energy = data['energies'][:, :, chosen].sum(axis=2)
    return bool(screening.rows_quiet(energy[master['cfg']['quiet_receiver_ids']], master['cfg'], q).all())


def solve(master, instance, data, A, policy, q, objective='time', seconds=30.,
          time_cap=None, exposure_cap=None, full=True):
    started = time.perf_counter(); cfg = master['cfg']; opts = data['opts']; n = len(opts)
    A = set(A); N = len(A); dt = cfg['step']
    costs = ([o['latency'] for o in opts] if objective == 'time' else
             [o['exposure'] for o in opts] if objective == 'exposure' else [-1.] * n)
    # Exposure units are small; use dimensionless coefficients of order one.
    scale = max([o['exposure'] for o in opts] + [1e-10]) if objective == 'exposure' else 1.
    costs = [x / scale for x in costs]
    bounds = [1.] * n
    if policy == 'route_first':
        routes = minimum_routes(master, instance)
        bounds = [float(o['route'] == routes[o['job']]) for o in opts]
    rr, cc, vv, lb, ub = [], [], [], [], []
    def var():
        costs.append(0.); bounds.append(1.); return len(costs)-1
    def add(cols, vals, low=-np.inf, high=np.inf):
        rr.extend([len(lb)] * len(cols)); cc.extend(cols); vv.extend(vals); lb.append(low); ub.append(high)
    for key, ks in data['resources'].items():
        add(ks, [1.] * len(ks), low=1. if full and key[0] == 'job' else -np.inf,
            high=cfg['fleet'] if key[0] == 'fleet' else 1.)
    if full:
        for j in A:
            if not any(o['job'] == j and bounds[k] for k, o in enumerate(opts)):
                return dict(status=2, message='No eligible option for a required customer', chosen=None,
                            lower=None, upper=None, seconds=time.perf_counter()-started, analytic=True)
    assert all(o['job'] in A for o in opts)
    ebase = [master['routes'][str(instance['jobs'][o['job']]['destination_node'])][0]['exposure_anchor'] for o in opts]
    fbase = [master['routes'][str(instance['jobs'][o['job']]['destination_node'])][0]['flight_seconds'] for o in opts]
    escale = max(ebase + [1e-10])
    add(list(range(n)), [(o['exposure']-cfg['exposure_factor']*e)/escale for o, e in zip(opts, ebase)], high=0.)
    add(list(range(n)), [o['flight']-cfg['route_factor']*f for o, f in zip(opts, fbase)], high=0.)
    if time_cap is not None: add(list(range(n)), [o['latency'] for o in opts], high=time_cap)
    if exposure_cap is not None: add(list(range(n)), [o['exposure']/escale for o in opts], high=exposure_cap/escale)
    E = data['energies']; C, H, _ = E.shape
    Qthreshold = core.PREF**2 * 10**(cfg['quiet_db']/10.)
    Pthreshold = core.PREF**2 * 10**(cfg['peak_db']/10.)
    protected = cfg['quiet_receiver_ids']; noisy = np.full((C, H), -1, int)
    threshold = np.asarray([min(Qthreshold, Pthreshold) if q and c in protected else Pthreshold for c in range(C)])
    for c, t in np.argwhere(data['upper'] > threshold[:, None]):
        row = E[c, t]; ks = np.flatnonzero(row).tolist()
        if data['upper'][c, t] > Pthreshold: add(ks, (row[ks]/Pthreshold).tolist(), high=1.)
        if q and c in protected and data['upper'][c, t] > Qthreshold:
            u = var(); noisy[c, t] = u
            add(ks+[u], (row[ks]/Qthreshold).tolist()+[-(data['upper'][c,t]/Qthreshold-1.)], high=1.)
    if q:
        Q = math.ceil(q/dt)+1; W = cfg['window']//dt
        assert not cfg.get('periodic', False)
        for c in protected:
            zs = []
            for s in range(H-Q+1):
                us = noisy[c, s:s+Q]; us = us[us >= 0].tolist()
                if not us: zs.append(-1); continue
                z = var(); zs.append(z); add(us+[z], [1.] * len(us)+[len(us)], high=len(us))
            for s in range(H-W+1):
                possible = zs[s:s+W-Q+1]
                if -1 not in possible: add(possible, [1.] * len(possible), low=1.)
    if policy == 'batch':
        ys = []
        for L, w, p in BATCH_LIBRARY:
            y = var(); ys.append(y)
            banned = [k for k, o in enumerate(opts) if (o['departure']-p) % L >= w]
            add(banned+[y], [1.] * len(banned)+[N], high=N)
        add(ys, [1.] * len(ys), low=1., high=1.)
    matrix = coo_matrix((vv, (rr, cc)), shape=(len(lb), len(costs))).tocsr()
    build_seconds = time.perf_counter()-started
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='Unrecognized options detected.*')
        raw = milp(costs, integrality=np.ones(len(costs)), bounds=Bounds(np.zeros(len(costs)), bounds),
                   constraints=LinearConstraint(matrix, lb, ub),
                   options=dict(time_limit=seconds, mip_rel_gap=0., threads=1, presolve=True))
    if raw.status not in (0, 1, 2): raise RuntimeError(str(raw))
    chosen = None if raw.x is None else np.flatnonzero(raw.x[:n] > .5).tolist()
    if chosen is not None:
        assert np.isfinite(raw.x).all()
        assert policy_valid(master, instance, data, chosen, A, policy, q, time_cap, full)
        if exposure_cap is not None:
            assert sum(opts[k]['exposure'] for k in chosen) <= exposure_cap+1e-8
    dual = getattr(raw, 'mip_dual_bound', None)
    dual = None if dual is None or not math.isfinite(dual) else float(dual)*scale
    upper = None if chosen is None else sum((opts[k]['latency'] if objective=='time' else
                opts[k]['exposure'] if objective=='exposure' else -1.) for k in chosen)
    pad = 1e-4 if objective == 'time' else 1e-9 if objective == 'exposure' else 1e-6
    gap = getattr(raw, 'mip_gap', None)
    return dict(status=int(raw.status), message=raw.message, chosen=chosen, lower=None if dual is None else dual-pad,
                upper=upper, seconds=time.perf_counter()-started, build_seconds=build_seconds,
                variables=len(costs), constraints=len(lb), nonzeros=int(matrix.nnz),
                objective=objective, objective_scale=scale, nominal_solver_seconds=seconds,
                gap=None if gap is None or not math.isfinite(float(gap)) else float(gap),
                analytic=False)
