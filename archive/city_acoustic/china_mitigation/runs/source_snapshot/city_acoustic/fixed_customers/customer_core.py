"""Fixed original customer IDs; only candidate options are restricted."""
from pathlib import Path
import copy, json, sys, time
import numpy as np

BASE = Path(__file__).resolve().parent
CITY = BASE.parent
ROOT = CITY.parent
sys.path.insert(0, str(CITY / 'interaction'))
import interaction_core as prior
core, legacy = prior.core, prior.legacy
configure, independent, reconstruct = prior.configure, prior.independent, prior.reconstruct
KEYS = ['environment', 'seed', 'regime', 'condition']
BUDGET = 10.0

def key(r):
    # CSV references serialize seeds as text; JSON solver records use integers.
    return (r['environment'], int(r['seed']), r['regime'], r['condition'])

def load_refs():
    old = {key(r): r for r in json.loads((CITY/'interaction/full_reference.json').read_text())}
    relaxed = {key(r): r for r in map(json.loads, (CITY/'interaction/runs/raw_results.jsonl').read_text().splitlines())}
    extra = {key(r): r for r in map(json.loads, (CITY/'bound_closure/runs/raw_results.jsonl').read_text().splitlines())}
    assert len(old) == len(relaxed) == 180 and set(old) == set(relaxed)
    assert len(extra) == 50 and set(extra) <= set(old)
    assert all(r['metrics']['served'] == r['capacity_upper'] for r in relaxed.values())
    return old, relaxed, extra

def restrict(data, instance, allowed, fleet):
    """Do not remap job IDs: coefficients keep their original per-customer anchors."""
    allowed = set(allowed)
    assert allowed <= set(range(instance['n']))
    keep = np.asarray([k for k, o in enumerate(data['opts']) if o['job'] in allowed], dtype=int)
    mapping = {int(k): i for i, k in enumerate(keep)}
    opts = [data['opts'][k] for k in keep]
    E = data['energies'][:, :, keep]
    resources = {r: [mapping[k] for k in ks if k in mapping] for r, ks in data['resources'].items()}
    resources = {r: ks for r, ks in resources.items() if ks}
    perjob = []
    for j in range(instance['n']):
        ks = [k for k, o in enumerate(opts) if o['job'] == j]
        perjob.append(E[:, :, ks].max(axis=2) if ks else np.zeros(E.shape[:2]))
    upper = np.sort(np.stack(perjob, axis=2), axis=2)[:, :, -fleet:].sum(axis=2)
    return dict(opts=opts, resources=resources, energies=E, upper=upper), keep

def restricted_solve(master, instance, data, allowed, q, budget=BUDGET):
    started = time.perf_counter()
    reduced, keep = restrict(data, instance, allowed, master['cfg']['fleet'])
    restriction_seconds = time.perf_counter() - started
    # Preparation/restriction is external, just as shared prepare was in prior stages.
    if len(keep):
        result = legacy.enhance(master, instance, reduced, q, budget=budget)
    else:
        result = legacy.analytic_record(master, instance, data, [], q, 0, 'analytic_no_allowed_options')
        result.update(raw_milp=None, heuristic_chosen=[], heuristic_metrics=result['metrics'],
                      solver_status=None, capacity_certified=True, solver_limit_seconds=0.,
                      pipeline_seconds=0., preprocess=dict(active_jobs=0, retained_options=0))
    def remap(record):
        record['chosen'] = [int(keep[k]) for k in record['chosen']]
        record['schedule'] = [data['opts'][k] for k in record['chosen']]
        record['metrics'] = core.metrics(master, instance, data, record['chosen'])
        assert set(record['metrics']['served_ids']) <= set(allowed)
        assert core.valid(master, instance, data, record['chosen'], 'joint', q)
    remap(result)
    if result['raw_milp'] is not None:
        remap(result['raw_milp'])
    result['heuristic_chosen'] = [int(keep[k]) for k in result['heuristic_chosen']]
    result['heuristic_metrics'] = core.metrics(master, instance, data, result['heuristic_chosen'])
    result.update(algorithm='A_restricted_C3', nominal_budget_seconds=budget,
                  allowed_job_ids=sorted(allowed), restriction_seconds=restriction_seconds,
                  restricted_to_original_option_indices=keep.tolist())
    assert result['capacity_upper'] <= len(allowed)
    return result

def witness(master, instance, data, chosen, q, source):
    chosen = sorted(chosen)
    assert len(chosen) == len(set(chosen))
    assert core.valid(master, instance, data, chosen, 'joint', q)
    r = legacy.analytic_record(master, instance, data, chosen, q, instance['n'], 'verified_witness')
    r.update(witness_source=source, algorithm='fixed_customer_evidence', solver_status=None,
             capacity_certified=False)
    return r

def choose_witness(candidates):
    return min(candidates, key=lambda r: (-r['metrics']['served'], r['metrics']['latency_seconds'],
               r['metrics']['flight_seconds'], r['metrics']['exposure_upper_pa2_s'], r['witness_source']))

def classify(target, baseline_passed, lower, upper):
    assert 0 <= lower <= upper <= target, 'Contradictory fixed-customer interval'
    if target == 0:
        assert baseline_passed
        return 'empty'
    if baseline_passed:
        assert lower == upper == target
        return 'already_compliant'
    if lower == target:
        return 'repaired'
    if upper < target:
        return 'cannot_preserve_all'
    return 'unresolved'

def interval_view(target, baseline_passed, candidate, upper_bounds):
    lower = candidate['metrics']['served']
    upper = min(v for _, v in upper_bounds)
    return dict(lower=lower, upper=upper, target=target,
                classification=classify(target, baseline_passed, lower, upper),
                cancellation_lower=target-upper, cancellation_upper=target-lower,
                witness_source=candidate['witness_source'],
                upper_sources=[s for s, v in upper_bounds if v == upper])

def costs(instance, baseline, repaired, speed):
    """Paired, signed witness costs. No secondary optimality is implied."""
    old = {s['job']: s for s in baseline['schedule']}
    new = {s['job']: s for s in repaired['schedule']}
    assert old and set(old) == set(new)
    rows = []
    for j in sorted(old):
        a, b = old[j], new[j]
        release = instance['jobs'][j]['release']
        rows.append(dict(job=j, old_route=a['route'], new_route=b['route'],
            old_departure=a['departure'], new_departure=b['departure'],
            old_arrival=a['arrival'], new_arrival=b['arrival'],
            old_latency=a['latency'], new_latency=b['latency'],
            latency_delta=b['latency']-a['latency'],
            old_wait=a['departure']-release, new_wait=b['departure']-release,
            wait_delta=b['departure']-a['departure'],
            old_flight=a['flight'], new_flight=b['flight'], flight_delta=b['flight']-a['flight'],
            route_changed=a['route'] != b['route'], departure_changed=a['departure'] != b['departure']))
    om, nm = baseline['metrics'], repaired['metrics']
    return dict(customers=len(rows),
        old_total_latency=om['latency_seconds'], new_total_latency=nm['latency_seconds'],
        total_latency_delta=nm['latency_seconds']-om['latency_seconds'],
        mean_latency_delta=(nm['latency_seconds']-om['latency_seconds'])/len(rows),
        old_max_latency=max(r['old_latency'] for r in rows), new_max_latency=max(r['new_latency'] for r in rows),
        max_customer_latency_increase=max(0., max(r['latency_delta'] for r in rows)),
        customers_later=sum(r['latency_delta']>1e-7 for r in rows),
        customers_earlier=sum(r['latency_delta'] < -1e-7 for r in rows),
        old_total_wait=sum(r['old_wait'] for r in rows), new_total_wait=sum(r['new_wait'] for r in rows),
        total_wait_delta=sum(r['wait_delta'] for r in rows),
        old_flight_seconds=om['flight_seconds'], new_flight_seconds=nm['flight_seconds'],
        flight_seconds_delta=nm['flight_seconds']-om['flight_seconds'],
        old_distance_m=om['flight_seconds']*speed, new_distance_m=nm['flight_seconds']*speed,
        distance_m_delta=(nm['flight_seconds']-om['flight_seconds'])*speed,
        old_exposure=om['exposure_upper_pa2_s'], new_exposure=nm['exposure_upper_pa2_s'],
        exposure_delta=nm['exposure_upper_pa2_s']-om['exposure_upper_pa2_s'],
        route_changes=sum(r['route_changed'] for r in rows),
        departure_changes=sum(r['departure_changed'] for r in rows),
        old_minimum_quiet=om['minimum_quiet_lower_seconds'],
        new_minimum_quiet=nm['minimum_quiet_lower_seconds']), rows
