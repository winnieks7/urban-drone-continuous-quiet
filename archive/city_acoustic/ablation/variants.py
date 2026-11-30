"""Two intermediate arms; endpoints call the existing implementations."""
import copy
import time
from common import ARMS, core, legacy


def screened_variant(master, instance, original, q, construct, budget):
    started = time.perf_counter()
    reduced, keep, diag = legacy.screen(master, instance, original, q)
    filter_seconds = time.perf_counter() - started
    g = []
    gd = dict(enabled=construct, seconds=0., served=0, policies=[])
    if len(keep) == 0:
        r = legacy.analytic_record(master, instance, original, [], q, 0, 'analytic_no_options')
        raw = None
        remaining = 0.
    else:
        if construct:
            reduced_g, gd = legacy.greedy(master, instance, reduced, q, budget=min(2., max(0., budget - (time.perf_counter() - started))))
            g = [int(keep[k]) for k in reduced_g]
            gd.update(enabled=True, served=len(g))
            assert core.valid(master, instance, original, g, 'joint', q)
        remaining = budget - (time.perf_counter() - started)
        if remaining > 0:
            # C1 and C2 both omit the capacity cutoff. C2 may still return its own witness.
            raw = core.solve(master, instance, reduced, 'joint', q, seconds=remaining, minimum_served=None)
            raw['chosen'] = [int(keep[k]) for k in raw['chosen']]
            raw.update(schedule=[original['opts'][k] for k in raw['chosen']],
                       solver_status=raw['status'], solve_kind='milp',
                       metrics=core.metrics(master, instance, original, raw['chosen']))
            r = copy.deepcopy(raw)
        else:
            raw = None
            r = legacy.analytic_record(master, instance, original, g, q, diag['active_jobs'], 'preprocessing_budget_exhausted')
        r['capacity_upper'] = min(r['capacity_upper'], diag['active_jobs'])
        if construct and r['metrics']['served'] < len(g):
            r.update(chosen=g, schedule=[original['opts'][k] for k in g],
                     metrics=core.metrics(master, instance, original, g),
                     objective=-len(g), solution_source='verified_greedy_bound')
    assert core.valid(master, instance, original, r['chosen'], 'joint', q)
    assert r['metrics']['served'] <= r['capacity_upper']
    r.update(preprocess=diag, preprocess_seconds=filter_seconds, greedy=gd,
             solver_limit_seconds=max(0., remaining), raw_milp=raw,
             raw_solver_capacity_upper=None if raw is None else raw['capacity_upper'],
             heuristic_chosen=g if construct else None,
             heuristic_metrics=core.metrics(master, instance, original, g) if construct else None,
             raw_solver_gap=None if raw is None else raw['gap'],
             raw_solver_dual_bound=None if raw is None else raw['dual_bound'],
             gap=None, dual_bound=None,
             capacity_certified=r['metrics']['served'] == r['capacity_upper'])
    r['optimality_certified'] = r['capacity_certified']
    r['pipeline_seconds'] = time.perf_counter() - started
    return r


def evaluate(master, instance, data, q, arm, budget=10.):
    assert master['cfg']['solver_threads'] == 1 and master['cfg']['solver_presolve'] is True
    assert arm in ARMS
    if arm == ARMS[0]:
        r = legacy.plain(master, instance, data, q, budget=budget)
    elif arm == ARMS[3]:
        r = legacy.enhance(master, instance, data, q, budget=budget)
    else:
        r = screened_variant(master, instance, data, q, construct=arm == ARMS[2], budget=budget)
    r.update(algorithm=arm, solver_threads_requested=1, solver_presolve_requested=True,
             components=dict(screen=arm != ARMS[0], rebuild=arm != ARMS[0],
                             construction=arm in ARMS[2:], fallback=arm in ARMS[2:],
                             cutoff=arm == ARMS[3]))
    return r
