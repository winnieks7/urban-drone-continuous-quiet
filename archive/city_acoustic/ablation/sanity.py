"""Tiny exhaustive oracle and actual component-call checks; no performance data."""
import copy, importlib.util, itertools, json
from common import BASE, CITY, ARMS, core, legacy
from variants import evaluate

spec = importlib.util.spec_from_file_location('parent_sanity', CITY / 'presolve/sanity.py')
parent = importlib.util.module_from_spec(spec); spec.loader.exec_module(parent)


def main():
    # Spy the exact native class instantiated by scipy's wrapper, then inspect actual options.
    import scipy.optimize._highspy._core as native
    original_class = native._Highs; objects = []
    def capture():
        obj = original_class(); objects.append(obj); return obj
    native._Highs = capture
    try:
        m, inst = parent.fixture(False, [0], False)
        m['cfg'].update(solver_threads=1, solver_presolve=True)
        core.solve(m, inst, core.prepare(m, inst), 'joint', 0)
    finally: native._Highs = original_class
    witness = [dict(threads=int(h.getOptionValue('threads')[1]), presolve=h.getOptionValue('presolve')[1]) for h in objects]
    assert witness and all(h['threads'] == 1 and h['presolve'] == 'on' for h in witness)
    checks = []; preserved = 0
    for periodic, protected, edge in itertools.product([False, True], [[0], [0, 1]], [False, True]):
        m, inst = parent.fixture(periodic, protected, edge); m['cfg'].update(solver_threads=1, solver_presolve=True)
        d = core.prepare(m, inst); groups = [[None] + [k for k, o in enumerate(d['opts']) if o['job'] == j] for j in range(3)]
        for q in [0, 15, 25]:
            reduced, keep, diag = legacy.screen(m, inst, d, q); best = 0
            for tup in itertools.product(*groups):
                chosen = [k for k in tup if k is not None]
                expected = parent.cov.oracle(m, inst, d, chosen, q)
                assert expected == core.valid(m, inst, d, chosen, 'joint', q)
                if expected:
                    assert set(chosen) <= set(keep); best = max(best, len(chosen)); preserved += 1
            for arm in ARMS:
                r = evaluate(m, inst, d, q, arm)
                assert r['capacity_certified'] and r['metrics']['served'] == r['capacity_upper'] == best
            checks.append(dict(periodic=periodic, protected=protected, edge=edge, q=q, optimum=best, all_four_passed=True))
    # Actual calls, not metadata, distinguish C0/C1/C2/C3. A stub simulates no incumbent.
    m, inst = parent.fixture(False, [0], False); m['cfg'].update(solver_threads=1, solver_presolve=True)
    d = core.prepare(m, inst); old_core, old_legacy, old_greedy = core.solve, legacy.solve, legacy.greedy
    logs = []
    def no_incumbent(master, instance, data, method, q, seconds=None, minimum_served=None):
        logs.append(('solve', minimum_served, len(data['opts'])))
        r = legacy.analytic_record(master, instance, data, [], q, instance['n'], 'empty_fallback')
        r.update(status=1, solver_status=1, solve_kind='milp', optimality_certified=False); return r
    def greedy_spy(*args, **kwargs):
        logs.append(('greedy',)); return old_greedy(*args, **kwargs)
    core.solve = legacy.solve = no_incumbent; legacy.greedy = greedy_spy
    call_checks = []
    try:
        for arm in ARMS:
            logs.clear(); r = evaluate(m, inst, d, 0, arm); calls = copy.deepcopy(logs)
            assert sum(c[0] == 'greedy' for c in calls) == int(arm in ARMS[2:])
            solver = [c for c in calls if c[0] == 'solve']; assert len(solver) == 1
            assert solver[0][1] == (r['greedy']['served'] if arm == ARMS[3] else None)
            assert r['solver_status'] == 1
            if arm in ARMS[2:]:
                assert r['metrics']['served'] > 0 and r['solution_source'] == 'verified_greedy_bound'
                assert r['raw_milp']['metrics']['served'] == 0
            else: assert r['metrics']['served'] == 0
            call_checks.append(dict(arm=arm, calls=calls, returned=r['metrics']['served'], solver_status=r['solver_status']))
    finally: core.solve, legacy.solve, legacy.greedy = old_core, old_legacy, old_greedy
    # Each screening arm has a valid analytic empty certificate with no solver call.
    empty = copy.deepcopy(m); empty['cfg']['peak_db'] = -100.; de = core.prepare(empty, inst)
    for arm in ARMS[1:]:
        r = evaluate(empty, inst, de, 0, arm)
        assert r['solver_status'] is None and r['solve_kind'] == 'analytic_no_options' and r['capacity_upper'] == r['metrics']['served'] == 0
    # Dose is an aggregate accepted-job budget. Screening may not reject a solo overspender.
    cfg = dict(height=1., speed=1., hover=0., turnaround=0., fleet=2, horizon=40, step=1, window=20,
        departure_step=5, quiet_db=110., peak_db=110., route_factor=1., exposure_factor=1., seconds=10., objective='capacity',
        enforce_edge_capacity=False, periodic=False, quiet_receiver_ids=[0], solver_threads=1, solver_presolve=True)
    def route(e): return dict(flight_seconds=10., arrival=5., rotor_end=10., end=10., energy=[[e/10]*10], exposure_upper=e, edge_slots=[])
    inst = dict(id='budget_complement', seed=1, n=2, jobs=[dict(id=0, destination_node=0, release=0, due=5), dict(id=1, destination_node=1, release=15, due=20)])
    m = dict(cfg=cfg, receivers=[[0, 0]], routes={'0': [route(1.), route(1.5)], '1': [route(1.), route(.4)]}); d = core.prepare(m, inst)
    a = next(k for k, o in enumerate(d['opts']) if o['job'] == 0 and o['route'] == 1)
    b = next(k for k, o in enumerate(d['opts']) if o['job'] == 1 and o['route'] == 1)
    assert not core.valid(m, inst, d, [a], 'joint', 0) and core.valid(m, inst, d, [a, b], 'joint', 0)
    assert {a, b} <= set(legacy.screen(m, inst, d, 0)[1])
    for arm in ARMS: assert evaluate(m, inst, d, 0, arm)['metrics']['served'] == 2
    result = dict(passed=True, exhaustive_cases=24, arm_solves=96, feasible_combinations_preserved=preserved,
        native_thread_witness=witness, component_call_checks=call_checks, analytic_empty_passed=True, budget_complementarity_passed=True, checks=checks)
    (BASE / 'sanity_results.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'checks'}))


if __name__ == '__main__': main()
