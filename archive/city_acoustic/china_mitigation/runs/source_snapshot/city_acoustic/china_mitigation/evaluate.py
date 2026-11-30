"""Paired mitigation of a fixed commitment set and a fixed approved option catalogue."""
from pathlib import Path
import copy
import sys
import numpy as np

BASE = Path(__file__).resolve().parent
CITY = BASE.parent
sys.path.insert(0, str(CITY / 'china_multidate'))
import evaluate as prior_evaluate

# This file is loaded under a unique module name by run.py and sanity.py.
timing = prior_evaluate.timing
core, legacy = timing.core, timing.legacy
customer = timing.prior
independent, reconstruct = timing.independent, timing.reconstruct
VARIANTS = [dict(id='nominal', fleet=2, db=0), dict(id='fleet3', fleet=3, db=0),
            dict(id='quiet3db', fleet=2, db=-3), dict(id='combined', fleet=3, db=-3)]
QUIET = [360, 180]


def key(c):
    return f"{c['variant']}_q{c['q']}"


def easier(a, b):
    """Every b-feasible schedule is a-feasible with fixed catalogue and absolute budgets."""
    return a['q'] <= b['q'] and a['fleet'] >= b['fleet'] and a['db'] <= b['db']


def transform(original, variant):
    m = copy.deepcopy(original)
    scale = 10. ** (variant['db'] / 10.)
    m['cfg'].update(fleet=variant['fleet'], quiet_receiver_ids=list(range(32)), periodic=False,
                    objective='capacity', solver_threads=1, solver_presolve=True,
                    exposure_factor=original['cfg']['exposure_factor'] / scale)
    m['source']['K'] *= scale
    m['source']['hover_K'] *= scale
    for routes in m['routes'].values():
        for r in routes:
            r['energy'] = (np.asarray(r['energy']) * scale).tolist()
            r['exposure_upper'] *= scale
            for leg in r.get('legs', []):
                leg['K'] *= scale
    m['mitigation'] = dict(**variant, energy_scale=scale,
                           exposure_anchor='absolute nominal-source per-original-customer budget')
    return m


def select_options(data, mapping, n_jobs, fleet):
    keep = np.asarray(mapping, dtype=int)
    assert len(set(mapping)) == len(mapping)
    inverse = {int(k): i for i, k in enumerate(keep)}
    opts = [data['opts'][k] for k in keep]
    E = data['energies'][:, :, keep]
    resources = {r: [inverse[k] for k in ks if k in inverse] for r, ks in data['resources'].items()}
    resources = {r: ks for r, ks in resources.items() if ks}
    perjob = []
    for j in range(n_jobs):
        ks = [k for k, o in enumerate(opts) if o['job'] == j]
        perjob.append(E[:, :, ks].max(axis=2) if ks else np.zeros(E.shape[:2]))
    upper = np.sort(np.stack(perjob, axis=2), axis=2)[:, :, -fleet:].sum(axis=2)
    return dict(opts=opts, resources=resources, energies=E, upper=upper)


class WitnessBank:
    """Re-evaluate each stored schedule using the target configuration's constraints."""
    def __init__(self, original, inst, data, A, mapping):
        self.master, self.inst, self.data = original, inst, data
        self.A, self.mapping = set(A), set(mapping)
        self.records, self.cache = {}, {}

    def add(self, chosen, source):
        ks = tuple(sorted(chosen))
        if len(ks) != len(set(ks)) or not set(ks) <= self.mapping:
            return False
        if not {self.data['opts'][k]['job'] for k in ks} <= self.A:
            return False
        if ks in self.records:
            return True
        opts = [self.data['opts'][k] for k in ks]
        selected = set(ks)
        counts = [(r, sum(k in selected for k in rr)) for r, rr in self.data['resources'].items()]
        base = [self.master['routes'][str(self.inst['jobs'][o['job']]['destination_node'])][0] for o in opts]
        self.records[ks] = dict(chosen=list(ks), source=source, served=len(ks),
            latency=sum(o['latency'] for o in opts), flight=sum(o['flight'] for o in opts),
            base_flight=sum(r['flight_seconds'] for r in base),
            absolute_exposure_budget=self.master['cfg']['exposure_factor'] * sum(r['exposure_upper'] for r in base),
            fleet_required=max((v for r, v in counts if r[0] == 'fleet'), default=0),
            other_resources_pass=all(v <= 1 for r, v in counts if r[0] != 'fleet'),
            energy=self.data['energies'][:, :, list(ks)].sum(axis=2))
        return True

    def eligible(self, c):
        cfg = self.master['cfg']
        peak = core.PREF ** 2 * 10 ** (cfg['peak_db'] / 10.)
        out = []
        for ks, r in self.records.items():
            ck = (ks, c['fleet'], c['db'], c['q'])
            if ck not in self.cache:
                energy = r['energy'] * 10 ** (c['db'] / 10.)
                valid = (r['other_resources_pass'] and r['fleet_required'] <= c['fleet']
                         and float(energy.max()) <= peak * (1 + 1e-12)
                         and float(energy.sum()) * cfg['step'] <= r['absolute_exposure_budget'] + 1e-9
                         and r['flight'] <= cfg['route_factor'] * r['base_flight'] + 1e-7
                         and bool(legacy.rows_quiet(energy, cfg, c['q']).all()))
                self.cache[ck] = valid
            if self.cache[ck]:
                out.append(r)
        assert out, 'Empty schedule must remain feasible'
        return out

    def best(self, c, full=None):
        rows = self.eligible(c)
        if full is not None:
            rows = [r for r in rows if r['served'] == full]
        assert rows
        return min(rows, key=lambda r: (-r['served'], r['latency'], r['chosen'], r['source']))


def walk_chosen(obj, path='M3'):
    if isinstance(obj, dict):
        if 'chosen' in obj and isinstance(obj['chosen'], list):
            yield obj['chosen'], path
        if 'heuristic_chosen' in obj:
            yield obj['heuristic_chosen'], path + '.heuristic'
        for k, v in obj.items():
            if isinstance(v, (dict, list)) and k not in ('schedule', 'metrics', 'chosen', 'heuristic_chosen'):
                yield from walk_chosen(v, path + '.' + str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            if isinstance(v, (dict, list)):
                yield from walk_chosen(v, path + '.' + str(i))


def evaluate(original, inst, previous, budget=30., quiet=None, prepare_data=None, progress=None):
    quiet = QUIET if quiet is None else quiet
    A = set(previous['allowed_job_ids']); N = len(A)
    assert previous['reference_capacity_closed'] and N > 0
    mapping = previous['pool_original_indices']
    masters = {v['id']: transform(original, v) for v in VARIANTS}
    factory = core.prepare if prepare_data is None else prepare_data
    data = {v['id']: factory(masters[v['id']], inst) for v in VARIANTS}
    base_data = data['nominal']
    pools = {v['id']: select_options(data[v['id']], mapping, inst['n'], v['fleet']) for v in VARIANTS}
    const = timing.constants(inst, pools['nominal'], A)
    for v in VARIANTS:
        assert timing.constants(inst, pools[v['id']], A) == const
        assert [(o['job'], o['route'], o['departure'], o['arrival']) for o in data[v['id']]['opts']] == [
            (o['job'], o['route'], o['departure'], o['arrival']) for o in base_data['opts']]
    bank = WitnessBank(masters['nominal'], inst, base_data, A, mapping)
    bank.add([], 'empty')
    imported = []
    for chosen, source in walk_chosen(previous):
        if bank.add(chosen, source):
            imported.append(dict(chosen=chosen, source=source))
    targets, entries = [], []
    requests = actual = 0
    analytic = max(0., const['analytic_minimum'] - timing.BOUND_PAD)

    def add_target(label, record, c):
        targets.append(dict(label=label, variant=c['variant'], q=c['q'], record=record))

    def add_record(label, record, c):
        assert bank.add(record['chosen'], label)
        add_target(label, record, c)

    for v in VARIANTS:
        vid = v['id']; m = masters[vid]; d = data[vid]; pool = pools[vid]
        for q in [0] + list(quiet):
            c = dict(variant=vid, fleet=v['fleet'], db=v['db'], q=q)
            label = key(c)
            e = dict(**c, capacity=None, time_raw=None, capacity_upper=N, time_lower=analytic,
                     origin='archived_M3' if vid == 'nominal' else 'new_M4')
            if vid == 'nominal':
                if q == 0:
                    e['time_lower'] = previous['R_time']['time_lower']
                else:
                    old = next(x for x in previous['settings'] if x['q'] == q and x['receivers'] == 32)
                    e['capacity_upper'] = old['retention']['upper']
                    e['archived_classification'] = old['classification']
                    if old['time'] is not None:
                        e['time_lower'] = old['time']['cumulative']['F']['lower']
                e['gate_full'] = bank.best(c)['served'] == N
            else:
                if bank.best(c)['served'] < N:
                    cap = prior_evaluate.solve_capacity(m, inst, d, pool, mapping, A, q, budget)
                    e['capacity'] = cap; e['capacity_upper'] = cap['capacity_upper']
                    requests += 1; actual += int(cap['raw_milp'] is not None)
                    add_record(label + '_capacity', cap, c)
                    if cap['raw_milp'] is not None:
                        add_record(label + '_capacity_raw', cap['raw_milp'], c)
                    h = copy.deepcopy(cap)
                    h.update(chosen=cap['heuristic_chosen'], schedule=[d['opts'][k] for k in cap['heuristic_chosen']],
                             metrics=cap['heuristic_metrics'])
                    add_record(label + '_capacity_heuristic', h, c)
                e['gate_full'] = bank.best(c)['served'] == N
                if e['gate_full']:
                    t = timing.solve_arm(m, inst, d, pool, mapping, A, q, label, budget)
                    requests += 1; actual += 1
                    e['time_raw'] = t; e['time_lower'] = t['time_lower']
                    add_record(label + '_time', t, c)
            entries.append(e)
            if progress:
                progress(label, dict(full=e['gate_full'], capacity_upper=e['capacity_upper'],
                                     time_status=None if e['time_raw'] is None else e['time_raw']['status']))

    # All allocated calls finish before the final common-evidence comparison.
    for e in entries:
        m, d = masters[e['variant']], data[e['variant']]
        best = bank.best(e)
        r = customer.witness(m, inst, d, best['chosen'], e['q'], best['source'])
        r['capacity_upper'] = N
        uppers = [(key(x), x['capacity_upper']) for x in entries if easier(x, e)]
        upper = min(v for _, v in uppers)
        lower = best['served']
        assert 0 <= lower <= upper <= N
        e['retention'] = dict(lower=lower, upper=upper, target=N,
            classification='full_retention' if lower == N else ('cannot_preserve_all' if upper < N else 'unresolved'),
            upper_sources=[s for s, v in uppers if v == upper], witness_source=best['source'])
        e['retention_witness'] = r; e['time_interval'] = None
        add_target(key(e) + '_retention_final', r, e)
        if lower == N:
            tw = timing.witness(m, inst, d, best['chosen'], A, e['q'], best['source'])
            lowers = [(key(x), x['time_lower']) for x in entries if easier(x, e)]
            lb = max(v for _, v in lowers)
            e['time_interval'] = timing.arm_interval(lb, tw, [s for s, v in lowers if v == lb])
            e['time_witness'] = tw
            add_target(key(e) + '_time_final', tw, e)
    settings = []
    for e in entries:
        if e['q'] == 0:
            assert e['retention']['lower'] == N, 'Every mitigation admits the nominal reference witness'
            continue
        r = next(x for x in entries if x['variant'] == e['variant'] and x['q'] == 0)
        e['quiet_premium'] = None if e['time_interval'] is None else timing.delta_interval(r['time_interval'], e['time_interval'], N)
        nominal = next(x for x in entries if x['variant'] == 'nominal' and x['q'] == e['q'])
        e['certified_rescue'] = nominal['retention']['upper'] < N and e['retention']['lower'] == N
        e['nominal_unresolved_to_full'] = nominal['retention']['classification'] == 'unresolved' and e['retention']['lower'] == N
        e['time_saving_vs_nominal'] = None
        if nominal['time_interval'] is not None and e['time_interval'] is not None:
            bn, tr = nominal['time_interval'], e['time_interval']
            lo = max(0., bn['lower'] - tr['upper'])
            hi = max(0., bn['upper'] - tr['lower'])
            assert lo <= hi
            e['time_saving_vs_nominal'] = dict(lower=lo, upper=hi, mean_lower=lo/N, mean_upper=hi/N,
                classification='positive' if lo > timing.COST_TOL else ('numerical_zero' if hi <= timing.COST_TOL else 'unresolved'))
            if e['variant'] == 'nominal':
                e['time_saving_vs_nominal'] = dict(lower=0., upper=0., mean_lower=0., mean_upper=0., classification='numerical_zero')
        settings.append(e)
    for a in entries:
        for b in entries:
            if easier(a, b):
                assert a['retention']['upper'] >= b['retention']['lower']
                if a['time_interval'] is not None and b['time_interval'] is not None:
                    assert a['time_interval']['lower'] <= b['time_interval']['upper']
    assert requests <= 15
    result = dict(target=N, allowed_job_ids=sorted(A), pool_original_indices=mapping, constants=const,
        variants=VARIANTS, quiet_seconds=list(quiet), arms=entries, settings=settings,
        imported_witnesses=imported, shared_evidence_schedules=[dict(chosen=r['chosen'], source=r['source']) for r in bank.records.values()],
        requests=requests, actual_milp_calls=actual, reference_customer_source='M3 nominal reference; not re-selected',
        exposure_budget='nominal-source absolute per-selected-customer anchors',
        catalogue_scope='M3 common q360/r32 singleton-qualified options; fixed across mitigations')
    return result, targets, masters, data
