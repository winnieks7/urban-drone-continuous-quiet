"""Exhaustive constructed fixtures for mitigation logic, never empirical evidence."""
from pathlib import Path
import importlib.util
import itertools
import json
import sys
import numpy as np

BASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('mitigation_evaluator', BASE / 'evaluate.py')
ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)
spec2 = importlib.util.spec_from_file_location('multidate_fixture', BASE.parent / 'china_multidate/sanity.py')
fixture_module = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(fixture_module)


def fixture(kind):
    m, inst, d = fixture_module.fixture('positive' if kind == 'positive' else 'loss')
    if kind == 'fleet':
        inst['n'] = 3
        inst['jobs'] = [dict(id=j, destination_node=j, release=0, due=12) for j in range(3)]
        pairs = [(0, 0), (1, 0), (2, 0), (2, 3)]
        E = np.zeros((32, 12, 4))
        opts = [dict(job=j, route=0, departure=t, arrival=t+1, end=t+1, rotor_end=t+1,
                     latency=t+1, exposure=0., flight=1., is_min_noise=True) for j, t in pairs]
        resources = {('job', j): [k for k, o in enumerate(opts) if o['job'] == j] for j in range(3)}
        resources[('fleet', 0)] = [0, 1, 2]
        resources[('fleet', 3)] = [3]
        d = dict(opts=opts, energies=E, resources=resources, upper=E.sum(axis=2))
    else:
        d['energies'] *= .9
        for k, o in enumerate(d['opts']):
            o['exposure'] = float(d['energies'][:, :, k].sum())
        d['upper'] *= .9
    m['source'] = dict(K=1., hover_K=1., beta=0.)
    m['routes'] = {str(j): [dict(exposure_upper=next(o['exposure'] for o in d['opts'] if o['job'] == j),
        flight_seconds=1., energy=np.zeros((32, 12)).tolist(), legs=[])] for j in range(inst['n'])}
    m['instances'] = [inst]
    return m, inst, d


def main():
    a = dict(q=4, fleet=3, db=0); b = dict(q=4, fleet=2, db=-3)
    assert not ev.easier(a, b) and not ev.easier(b, a)
    reports = []
    for kind in ['positive', 'loss', 'fleet']:
        m, inst, data = fixture(kind)
        previous, _ = ev.prior_evaluate.evaluate(m, inst, data, budget=5.,
            conditions=[dict(q=q, receivers=32) for q in [4, 2]])
        assert previous['target'] == inst['n']
        def prepare(master, _):
            scale = master['mitigation']['energy_scale']
            opts = [dict(o, exposure=o['exposure']*scale) for o in data['opts']]
            scaled = dict(opts=opts, energies=data['energies']*scale, resources=data['resources'])
            return ev.select_options(scaled, list(range(len(opts))), inst['n'], master['cfg']['fleet'])
        r, _, masters, datasets = ev.evaluate(m, inst, previous, budget=5., quiet=[4, 2], prepare_data=prepare)
        mapping = previous['pool_original_indices']
        subsets = [list(ss) for n in range(len(mapping)+1) for ss in itertools.combinations(mapping, n)]
        truths = {}
        for arm in r['arms']:
            mm, dd = masters[arm['variant']], datasets[arm['variant']]
            feasible = [ss for ss in subsets if ev.core.valid(mm, inst, dd, ss, 'joint', arm['q'])]
            count = max(map(len, feasible))
            exact_time = None if count < r['target'] else min(sum(dd['opts'][k]['latency'] for k in ss) for ss in feasible if len(ss) == count)
            assert arm['retention']['lower'] == arm['retention']['upper'] == count
            if exact_time is not None:
                iv = arm['time_interval']
                assert iv['lower']-1e-8 <= exact_time <= iv['upper']+1e-8
                assert iv['upper'] - iv['lower'] < .001
            for j in range(inst['n']):
                original_budget = m['cfg']['exposure_factor'] * m['routes'][str(j)][0]['exposure_upper']
                changed_budget = mm['cfg']['exposure_factor'] * mm['routes'][str(j)][0]['exposure_upper']
                assert abs(original_budget - changed_budget) < 1e-12
            truths[ev.key(arm)] = dict(capacity=count, minimum_time=exact_time)
        for setting in r['settings']:
            k = ev.key(setting); own = truths[k]['minimum_time']
            ref = truths[f"{setting['variant']}_q0"]['minimum_time']
            if own is not None:
                iv = setting['quiet_premium']; exact = own-ref
                assert iv['lower']-1e-8 <= exact <= iv['upper']+1e-8
            nominal = truths[f"nominal_q{setting['q']}"]['minimum_time']
            if nominal is not None and own is not None:
                iv = setting['time_saving_vs_nominal']; exact = nominal-own
                assert iv['lower']-1e-8 <= exact <= iv['upper']+1e-8
        if kind == 'loss':
            assert truths['nominal_q4']['capacity'] == 1
            assert truths['fleet3_q4']['capacity'] == 1
            assert truths['quiet3db_q4']['capacity'] == 2
            assert next(x for x in r['settings'] if ev.key(x) == 'quiet3db_q4')['certified_rescue']
        if kind == 'fleet':
            assert truths['nominal_q4']['minimum_time'] == 6
            assert truths['fleet3_q4']['minimum_time'] == 3
        reports.append(dict(kind=kind, subsets=len(subsets), truths=truths, passed=True))
    result = dict(passed=True, evaluation_type='constructed_logic_fixtures',
                  scope='Exhaustive numerical correctness only; not observed Shanghai results',
                  fixed_absolute_budget_checked=True, incomparable_interventions_checked=True, reports=reports)
    (BASE / 'sanity_results.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
