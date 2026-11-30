"""Matched singleton-eligible relaxation; original model code remains untouched."""
from pathlib import Path
import copy, sys, time, math
import numpy as np
BASE = Path(__file__).resolve().parent
CITY = BASE.parent
ROOT = CITY.parent
sys.path.insert(0, str(CITY / 'ablation'))
import common as parent
core, legacy = parent.core, parent.legacy
configure, independent = parent.configure, parent.independent
reconstruct = parent.legacy_run.reconstruct
REGIMES = parent.REGIMES
CONDITIONS = ['q6_r8', 'q6_r32']
ENVS = ['road_west', 'road_east', 'road_shortcuts_west', 'road_shortcuts_east', 'road_west_fleet4']
SEEDS = list(range(801, 807))


def relax(master, instance, original, q, budget=10.):
    started = time.perf_counter()
    reduced, keep, diag = legacy.screen(master, instance, original, q)
    screening_seconds = time.perf_counter() - started
    if not len(keep):
        r = legacy.analytic_record(master, instance, original, [], 0, 0, 'analytic_no_options')
        r.update(raw_milp=None, heuristic_chosen=[], heuristic_metrics=r['metrics'],
                 capacity_certified=True, solver_limit_seconds=0.)
    else:
        r = legacy.enhance(master, instance, reduced, 0, budget=max(0., budget-screening_seconds))
        assert r['preprocess']['retained_options'] == len(keep)
        def remap(record):
            record['chosen'] = [int(keep[k]) for k in record['chosen']]
            record['schedule'] = [original['opts'][k] for k in record['chosen']]
            record['metrics'] = core.metrics(master, instance, original, record['chosen'])
        remap(r)
        if r['raw_milp'] is not None: remap(r['raw_milp'])
        r['heuristic_chosen'] = [int(keep[k]) for k in r['heuristic_chosen']]
        r['heuristic_metrics'] = core.metrics(master, instance, original, r['heuristic_chosen'])
    assert set(r['chosen']) <= set(keep)
    assert core.valid(master, instance, original, r['chosen'], 'joint', 0)
    r.update(algorithm='R_singleton_only', singleton_quiet_seconds=q,
             singleton_screen=diag, singleton_screen_seconds=screening_seconds,
             pipeline_seconds=time.perf_counter()-started)
    return r


def quiet_diagnostic(master, data, chosen, q):
    """Return every violating padded-model window, separate from continuous metrics."""
    cfg = master['cfg']; dt = cfg['step']; H = cfg['horizon']//dt
    W = cfg['window']//dt; Q = math.ceil(q/dt)+1
    threshold = core.PREF**2*10**(cfg['quiet_db']/10)
    E = data['energies'][:, :, chosen]
    energy = E.sum(axis=2)
    receivers = []
    for c in cfg['quiet_receiver_ids']:
        row = energy[c]; extended = np.tile(row, 2) if cfg.get('periodic', False) else row
        starts = range(H) if cfg.get('periodic', False) else range(H-W+1)
        failures = []
        for start in starts:
            best = streak = 0
            for good in extended[start:start+W] <= threshold+1e-14:
                streak = streak+1 if good else 0
                best = max(best, streak)
            if best < Q: failures.append((start, int(best)))
        if failures:
            start, best = failures[0]; slots = np.arange(start, start+W)%H
            part = E[c][slots]
            noisy = part.sum(axis=1)>threshold+1e-14
            contributors = [dict(option=int(k), job=data['opts'][k]['job'],
                                  positive_bins=int((part[:,j]>0).sum()),
                                  individually_noisy_bins=int((part[:,j]>threshold+1e-14).sum()))
                            for j,k in enumerate(chosen) if (part[:,j]>0).any()]
            receivers.append(dict(receiver=c, failing_start_bins=[s for s,_ in failures],
                first_window_seconds=[start*dt,(start+W)*dt], first_longest_quiet_block_seconds=best*dt,
                first_noisy_bins=int(noisy.sum()),
                first_sum_only_threshold_crossings=int((noisy & (part<=threshold+1e-14).all(axis=1)).sum()),
                first_window_contributors=contributors))
    passed = not receivers
    assert passed == bool(legacy.rows_quiet(energy[cfg['quiet_receiver_ids']],cfg,q).all())
    return dict(padded_model_passed=passed, required_block_seconds=Q*dt,
                all_failing_windows=receivers)


def singleton_check(master, data, chosen, keep, q):
    assert set(chosen) <= set(keep)
    E = data['energies'][:, :, chosen]
    if chosen:
        assert E.max() <= core.PREF**2*10**(master['cfg']['peak_db']/10)*(1+1e-7)
        for c in master['cfg']['quiet_receiver_ids']:
            assert legacy.rows_quiet(E[c].T, master['cfg'], q).all()
    return dict(passed=True, selected_options=len(chosen), scope='singleton peak and padded quiet eligibility only; not individual cumulative budgets')


def compare(full, relaxed):
    lf, uf = full['metrics']['served'], full['capacity_upper']
    lr, ur = relaxed['metrics']['served'], relaxed['capacity_upper']
    assert 0 <= lf <= uf and 0 <= lr <= ur and ur >= lf
    lower, upper = max(0, lr-uf), ur-lf
    label = 'positive' if lr>uf else ('zero' if lf==uf==lr==ur else 'unresolved')
    return dict(full_lower=lf, full_upper=uf, relaxed_lower=lr, relaxed_upper=ur,
                delta_lower=lower, delta_upper=upper, classification=label)
