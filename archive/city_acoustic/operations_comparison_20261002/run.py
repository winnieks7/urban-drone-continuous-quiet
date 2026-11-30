"""Frozen, resumable 36-group comparison; archives every raw solve and witness."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import argparse, copy, hashlib, json, math, os, shutil, sys, time, traceback
import numpy as np
import scipy
from solver import BASE, CITY, core, screening, subset, minimum_routes, policy_valid, solve, BATCH_LIBRARY
from check_city import reconstruct, check

ROOT = CITY.parent
PREV = CITY / 'china_multidate'
QUIET = [0, 60, 180, 360]
CACHE = {}


def save(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+'\n')


def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def walk(obj):
    if isinstance(obj, dict):
        for name in ('chosen', 'heuristic_chosen'):
            if isinstance(obj.get(name), list): yield obj[name]
        for name, value in obj.items():
            if name not in ('chosen', 'heuristic_chosen', 'schedule', 'metrics'): yield from walk(value)
    elif isinstance(obj, list):
        for value in obj:
            if isinstance(value, (dict, list)): yield from walk(value)


def freeze():
    assert not (BASE/'registration.json').exists()
    sanity = json.loads((BASE/'sanity_results.json').read_text()); assert sanity['passed']
    cases = json.loads((PREV/'design.json').read_text())['cases']; assert len(cases) == 36
    plan = BASE/'refine-logs/EXPERIMENT_PLAN_20261002.md'
    shutil.copyfile(plan, BASE/'refine-logs/EXPERIMENT_PLAN.md')
    files = [plan, BASE/'refine-logs/EXPERIMENT_PLAN.md', BASE/'sanity_results.json'] + list(BASE.glob('*.py'))
    files += [CITY/'solve_city.py', CITY/'check_city.py', CITY/'presolve/algorithm.py', ROOT/'data_audit/audit_continuous_quiet.py']
    for t in cases:
        files += [PREV/'inputs'/t['environment']/'options.json', PREV/'inputs'/t['environment']/'city.json',
                  PREV/'runs'/f"g{t['index']:02d}"/'result.json',
                  CITY/'china_mitigation/runs'/f"g{t['index']:02d}"/'result.json']
    snap = BASE/'runs/source_snapshot'; snap.mkdir(parents=True, exist_ok=False)
    for p in set(files):
        if p.suffix in ('.py', '.md'):
            dest = snap/p.relative_to(ROOT); dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(p, dest)
    design = dict(cases=cases, quiet=QUIET, budget_seconds=30., exposure_stage_seconds=15.,
                  exposure_allowance_per_customer=[0, 60], batch_library=BATCH_LIBRARY,
                  workers=4, solver_threads=1, same_customer_records=275)
    save(BASE/'design.json', design); files += [BASE/'design.json']
    save(BASE/'registration.json', dict(created_utc=datetime.now(timezone.utc).isoformat(), design=design,
        files={str(p.relative_to(ROOT)):digest(p) for p in sorted(set(files))},
        runtime=dict(executable=sys.executable, python=sys.version, scipy=scipy.__version__, numpy=np.__version__,
                     reuse='unchanged local publication_selection/.venv; no rebuild', workers=4, solver_threads=1)))
    save(BASE/'queue_state.json', dict(status='frozen', completed=[], groups=36))
    print('Frozen design, code and inputs', flush=True)


def one_case(task):
    out = BASE/'runs'/f"g{task['index']:02d}"; out.mkdir(exist_ok=False)
    save(out/'task.json', task); started = time.perf_counter()
    try:
        env = task['environment']
        if env not in CACHE:
            original = json.loads((PREV/'inputs'/env/'options.json').read_text())
            city = json.loads((PREV/'inputs'/env/'city.json').read_text())
            CACHE[env] = (original, city, {})
        original, city, route_cache = CACHE[env]
        m = copy.copy(original); m['cfg'] = copy.deepcopy(original['cfg'])
        m['cfg'].update(quiet_receiver_ids=list(range(32)), periodic=False, solver_threads=1, solver_presolve=True)
        inst = next(i for i in m['instances'] if i['seed'] == task['seed'])
        previous = json.loads((PREV/'runs'/f"g{task['index']:02d}"/'result.json').read_text())
        mitigation = json.loads((CITY/'china_mitigation/runs'/f"g{task['index']:02d}"/'result.json').read_text())
        A = set(previous['allowed_job_ids']); assert previous['reference_capacity_closed']
        data = core.prepare(m, inst); strict = set(previous['pool_original_indices'])
        _, broad_map, broad_diag = screening.screen(m, inst, data, 0)
        broad = set(map(int, broad_map)); broad_A = {k for k in broad if data['opts'][k]['job'] in A}
        restricted = subset(data, sorted(broad_A), inst, m['cfg']['fleet'])
        _, kk, _ = screening.screen(m, inst, restricted, 360)
        assert {sorted(broad_A)[k] for k in kk} == strict
        bank = {}; eligibility_cache = {}; records = []; raw_count = 0
        def add(chosen, source):
            if chosen is None: return
            ks = tuple(sorted(map(int, chosen)))
            if ks in bank or not set(ks) <= broad: return
            if not policy_valid(m, inst, data, ks, range(inst['n']), 'joint', 0, full=False): return
            bank[ks] = dict(chosen=list(ks), source=source, jobs=sorted(data['opts'][k]['job'] for k in ks),
                            time=sum(data['opts'][k]['latency'] for k in ks),
                            exposure=sum(data['opts'][k]['exposure'] for k in ks))
        add([], 'empty')
        for archive_name, archive in [('M3', previous), ('M4', mitigation)]:
            for chosen in walk(archive): add(chosen, archive_name)
        reference = [r for ks, r in bank.items() if set(r['jobs']) == A and set(ks) <= strict]
        assert reference
        T0 = min(r['time'] for r in reference)
        def candidates(Aa, allowed, policy, q, time_cap=None, full=True):
            ans = []
            for ks, r in bank.items():
                if not set(ks) <= allowed or not set(r['jobs']) <= Aa: continue
                if full and set(r['jobs']) != Aa: continue
                if time_cap is not None and r['time'] > time_cap+1e-5: continue
                key = (ks, policy, q)
                if key not in eligibility_cache:
                    eligibility_cache[key] = policy_valid(m, inst, data, ks, range(inst['n']), policy, q, full=False)
                if eligibility_cache[key]: ans.append(r)
            return ans
        def raw_call(label, Aa, allowed, policy, q, objective='time', seconds=30., time_cap=None,
                     exposure_cap=None, full=True):
            nonlocal raw_count
            # Necessary singleton condition at the actual q: exact reduction of this model.
            outer = sorted(allowed); pool = subset(data, outer, inst, m['cfg']['fleet'])
            pool, keep, diag = screening.screen(m, inst, pool, q)
            mapping = [outer[k] for k in keep]
            if not mapping and not full:
                raw = dict(status=0, message='Empty eligible catalogue', chosen=[], lower=-1e-6, upper=0.,
                           seconds=0., analytic=True)
            else:
                raw = solve(m, inst, pool, Aa, policy, q, objective, seconds, time_cap, exposure_cap, full)
            if raw['chosen'] is not None: raw['chosen'] = [mapping[k] for k in raw['chosen']]
            raw.update(label=label, q=q, policy=policy, objective=objective, A=sorted(Aa), full=full,
                       time_cap=time_cap, exposure_cap=exposure_cap, options=len(mapping),
                       input_options=len(outer), mapping=mapping)
            with (out/'raw_solves.jsonl').open('a') as f: f.write(json.dumps(raw, allow_nan=False)+'\n')
            raw_count += int(not raw['analytic']); add(raw['chosen'], label)
            save(out/'progress.json', dict(stage=label, raw_milp_calls=raw_count, elapsed=time.perf_counter()-started))
            return raw
        def arm(label, Aa, allowed, policy, q, allowance=None):
            time_cap = None if allowance is None else T0 + allowance*len(Aa)
            r = dict(label=label, A=sorted(Aa), allowed=sorted(allowed), policy=policy, q=q,
                     allowance=allowance, time_cap=time_cap, raw=None, tie_raw=None, capacity_raw=None)
            if policy == 'exposure':
                r['raw'] = raw_call(label+'_exposure', Aa, allowed, policy, q, 'exposure', 15., time_cap)
                ws = candidates(Aa, allowed, policy, q, time_cap)
                if ws:
                    ecap = min(w['exposure'] for w in ws)+1e-9
                    r['tie_raw'] = raw_call(label+'_time_tie', Aa, allowed, policy, q, 'time', 15., time_cap, ecap)
            else:
                r['raw'] = raw_call(label, Aa, allowed, policy, q)
            ws = candidates(Aa, allowed, policy, q, time_cap)
            if r['raw']['status'] == 2: assert not ws, label
            if not ws:
                # Separately answers how many customers policy/quiet can retain;
                # the full-customer time allowance is not imposed on a subset.
                r['capacity_raw'] = raw_call(label+'_capacity', Aa, allowed, policy, q, 'capacity', 30., full=False)
            records.append(r)
            return r
        # Rotate policy order by group; no adaptive order based on success.
        policies = ['joint', 'route_first', 'batch', 'exposure0', 'exposure60']
        shift = task['index'] % len(policies); policies = policies[shift:]+policies[:shift]
        for q in QUIET:
            for policy in policies:
                arm(f'strict_{policy}_q{q}', A, strict, 'exposure' if policy.startswith('exposure') else policy,
                    q, int(policy[8:]) if policy.startswith('exposure') else None)
        # Exact-equivalence reuse is based on catalogues, not solver results.
        for q in QUIET:
            p = subset(data, sorted(broad_A), inst, 2); _, keep, _ = screening.screen(m, inst, p, q)
            effective = {sorted(broad_A)[k] for k in keep}
            if effective == strict:
                original_record = next(r for r in records if r['label'] == f'strict_joint_q{q}')
                r = copy.deepcopy(original_record); r.update(label=f'broad_joint_q{q}', allowed=sorted(broad_A),
                         alias_of=original_record['label'], alias_reason='Identical effective options after necessary singleton screening')
                records.append(r)
            else: arm(f'broad_joint_q{q}', A, broad_A, 'joint', q)
        # A new acceptance decision is reported separately from the fixed-A comparison.
        cap = raw_call('broad_acceptance', set(range(inst['n'])), broad, 'joint', 0, 'capacity', 30., full=False)
        ws = candidates(set(range(inst['n'])), broad, 'joint', 0, full=False)
        best = min(ws, key=lambda r:(-len(r['jobs']), r['time'], r['chosen']))
        new_A = set(best['jobs'])
        capacity_upper = inst['n'] if cap['lower'] is None else min(inst['n'], math.floor(-cap['lower']+1e-6))
        assert len(new_A) <= capacity_upper
        new_allowed = {k for k in broad if data['opts'][k]['job'] in new_A}
        for q in QUIET:
            if new_A == A:
                orig = next(r for r in records if r['label'] == f'broad_joint_q{q}')
                r = copy.deepcopy(orig); r.update(label=f'newA_joint_q{q}', alias_of=orig['label'], alias_reason='Same customer set')
                records.append(r)
            else: arm(f'newA_joint_q{q}', new_A, new_allowed, 'joint', q)
        # Common evidence assembly: raw solver outputs remain untouched.
        for r in records:
            Aa = set(r['A']); allowed = set(r['allowed'])
            ws = candidates(Aa, allowed, r['policy'], r['q'], r['time_cap'])
            r['classification'] = 'full_retention' if ws else ('infeasible' if r['raw']['status']==2 else 'unresolved')
            assert not (ws and r['raw']['status']==2)
            r['witness'] = None; r['interval'] = None
            if ws:
                if r['policy'] == 'exposure':
                    e = min(w['exposure'] for w in ws)
                    w = min((w for w in ws if w['exposure'] <= e+1e-9), key=lambda w:(w['time'],w['chosen']))
                    upper = w['exposure']; lb = max(0., r['raw']['lower'] or 0.)
                    metric = 'exposure_pa2_s'
                else:
                    w = min(ws, key=lambda w:(w['time'],w['chosen']))
                    upper = w['time']; lb = max(0., r['raw']['lower'] or 0.)
                    metric = 'total_completion_seconds'
                assert lb <= upper+1e-5, (r['label'],lb,upper)
                r['interval'] = dict(lower=lb, upper=upper, metric=metric, closed=upper-lb <= (1e-3 if metric.startswith('total') else 1e-8))
                r['witness'] = copy.deepcopy(w)
                r['witness']['metrics'] = core.metrics(m, inst, data, w['chosen'])
            if r['capacity_raw'] is not None:
                c = r['capacity_raw']; allws = candidates(Aa, allowed, r['policy'], r['q'], full=False)
                lower = max(len(w['jobs']) for w in allws)
                upper = len(Aa) if c['lower'] is None else min(len(Aa), math.floor(-c['lower']+1e-6))
                assert lower <= upper
                r['capacity_interval_without_time_cap'] = dict(lower=lower, upper=upper, target=len(Aa))
                if not ws and r['time_cap'] is None and upper<len(Aa): r['classification']='infeasible'
            # Avoid repeating raw mappings in every arm; raw_solves.jsonl is authoritative.
            for key in ('raw','tie_raw','capacity_raw'):
                if r[key] is not None: r[key] = {k:v for k,v in r[key].items() if k != 'mapping'}
        # Every distinct bank schedule is reconstructed from geometry, including partials.
        needed = {str(j['destination_node']) for j in inst['jobs']}
        for dest in needed:
            for rid, route in enumerate(m['routes'][dest]):
                if (dest,rid) not in route_cache: route_cache[(dest,rid)] = reconstruct(m, city, route)
        for w in bank.values():
            met = core.metrics(m, inst, data, w['chosen'])
            check_record = dict(instance=inst['id'], status=1, method='joint', quiet_seconds=0,
                                schedule=[data['opts'][k] for k in w['chosen']], metrics=met)
            checked = check(m, city, check_record, route_cache)
            with (out/'geometry_checks.jsonl').open('a') as f:
                f.write(json.dumps(dict(chosen=w['chosen'], source=w['source'], check=checked))+'\n')
        for r in records:
            if r['witness']:
                assert policy_valid(m,inst,data,r['witness']['chosen'],r['A'],r['policy'],r['q'],r['time_cap'])
                assert r['witness']['metrics']['minimum_quiet_lower_seconds'] >= r['q']-1e-7
        result = dict(**task, original_A=sorted(A), target=len(A), reference_time_cap_anchor=T0,
            original_options=len(data['opts']), strict_options=len(strict), broad_fixed_A_options=len(broad_A),
            broad_all_options=len(broad), arms=records, new_acceptance=dict(A=sorted(new_A),
                lower=len(new_A), upper=capacity_upper, capacity_closed=len(new_A)==capacity_upper,
                same_A=new_A==A, witness=best),
            bank=list(bank.values()), actual_milp_calls=raw_count, geometry_checks=len(bank),
            seconds=time.perf_counter()-started, all_checks_passed=True)
        save(out/'result.json', result)
        done = {k:result[k] for k in ('index','actual_milp_calls','geometry_checks','seconds','all_checks_passed')}
        done.update(arms=len(records), aliases=sum('alias_of' in r for r in records))
        save(out/'completion.json', done)
        return done
    except Exception:
        (out/'failure.txt').write_text(traceback.format_exc()); raise


def main():
    p = argparse.ArgumentParser(); p.add_argument('stage', choices=['freeze','run']); a=p.parse_args()
    if a.stage == 'freeze': freeze(); return
    for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'): assert os.environ.get(name)=='1'
    reg = json.loads((BASE/'registration.json').read_text())
    for p,h in reg['files'].items(): assert digest(ROOT/p)==h, p
    done = [json.loads(p.read_text()) for p in (BASE/'runs').glob('g*/completion.json')]
    completed = {d['index'] for d in done}; pending = [t for t in reg['design']['cases'] if t['index'] not in completed]
    with ProcessPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(one_case,t):t for t in pending}
        for f in as_completed(futures):
            d = f.result(); done.append(d); print(json.dumps(d), flush=True)
            save(BASE/'queue_state.json',dict(status='running',completed=sorted(x['index'] for x in done),groups=36))
    assert len(done)==36
    save(BASE/'completion.json',dict(groups=36,arms=sum(x['arms'] for x in done),
        actual_milp_calls=sum(x['actual_milp_calls'] for x in done),geometry_checks=sum(x['geometry_checks'] for x in done),
        aliases=sum(x['aliases'] for x in done),all_checks_passed=True))
    save(BASE/'queue_state.json',dict(status='completed',completed=list(range(36)),groups=36))


if __name__=='__main__': main()
