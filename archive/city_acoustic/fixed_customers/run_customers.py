"""All original R commitments, with one bounded solve per padded-quiet violation."""
import argparse, hashlib, os, platform, shutil, traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from customer_core import *

def save(p, value):
    p.write_text(json.dumps(value, indent=2)+'\n')

def freeze():
    assert not (BASE/'design.json').exists()
    assert json.loads((BASE/'sanity_results.json').read_text())['passed']
    assert json.loads((BASE/'code_review_gate.json').read_text())['passed']
    old, relaxed, extra = load_refs()
    problems = json.loads((CITY/'interaction/design.json').read_text())['problems']
    cases = []
    for p in problems:
        c = dict(environment=p['environment'], seed=p['seed'])
        if c not in cases: cases.append(c)
    design = dict(problems=problems, cases=cases, reference_pairs=180, expected_calls=120,
                  nominal_budget_seconds=BUDGET, workers=2, solver_threads=1, solver_presolve=True,
                  eligibility='all original R padded-model violations; no I2 outcome selection',
                  no_reference_injection=True)
    save(BASE/'design.json', design)
    paths = [CITY/n for n in ['solve_city.py','check_city.py','presolve/algorithm.py','presolve/run.py',
             'coverage/run.py','ablation/common.py','interaction/interaction_core.py']]
    paths += list(BASE.glob('*.py'))
    paths += [CITY/n for n in ['interaction/full_reference.json','interaction/runs/raw_results.jsonl',
              'interaction/design.json','bound_closure/runs/raw_results.jsonl',
              'bound_closure/summary/paired_all_views.csv']]
    paths += [ROOT/'data_audit/audit_continuous_quiet.py', ROOT/'refine-logs/CITY_SOUND_FIXED_CUSTOMERS_PLAN.md']
    for env in prior.ENVS: paths.extend((CITY/'unseen/inputs'/env).glob('*.json'))
    snapshot = BASE/'runs/source_snapshot'; snapshot.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for p in paths:
        relative = p.relative_to(ROOT); hashes[str(relative)] = hashlib.sha256(p.read_bytes()).hexdigest()
        if p.suffix in ['.py', '.md']:
            target = snapshot/relative; target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, target)
    save(BASE/'frozen_hashes.json', hashes)
    import scipy
    save(BASE/'runtime.json', dict(python=sys.version, executable=sys.executable, platform=platform.platform(),
         numpy=np.__version__, scipy=scipy.__version__, OMP_NUM_THREADS=os.environ.get('OMP_NUM_THREADS'),
         OPENBLAS_NUM_THREADS=os.environ.get('OPENBLAS_NUM_THREADS'),
         native_thread_witness=json.loads((BASE/'sanity_results.json').read_text())['native_thread_witness']))
    save(BASE/'queue_state.json', dict(status='frozen', completed=[], pending=cases))
    print(json.dumps(dict(frozen_problems=180, cases=len(cases), hashes=len(hashes))), flush=True)

def verify():
    for p, h in json.loads((BASE/'frozen_hashes.json').read_text()).items():
        assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest() == h, p
    assert os.environ.get('OMP_NUM_THREADS') == os.environ.get('OPENBLAS_NUM_THREADS') == '1'

def one_case(environment, seed):
    out = BASE/'runs'/environment/f's{seed}'; out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    try:
        folder = CITY/'unseen/inputs'/environment
        original = json.loads((folder/'options.json').read_text())
        city = json.loads((folder/'city.json').read_text())
        tasks = [p for p in json.loads((BASE/'design.json').read_text())['problems']
                 if p['environment'] == environment and p['seed'] == seed]
        instances = {i['regime']: i for i in original['instances'] if i['seed'] == seed}
        dests = {str(j['destination_node']) for inst in instances.values() for j in inst['jobs']}
        cache = {(d,k): reconstruct(original,city,r) for d,rs in original['routes'].items()
                 if d in dests for k,r in enumerate(rs)}
        old, relaxed, extra = load_refs()
        rows, checks, offered, paired_costs = [], [], [], []
        prepared = {}; calls = 0
        shutil.copyfile(ROOT/'refine-logs/CITY_SOUND_FIXED_CUSTOMERS_PLAN.md', out/'protocol.md')
        with (out/'results.jsonl').open('x') as f, (out/'checks.jsonl').open('x') as cf:
            for task in tasks:
                m, q = configure(original, task['regime'], task['condition']); assert q == 360
                inst = instances[task['regime']]
                assert [j['id'] for j in inst['jobs']] == list(range(inst['n']))
                if task['regime'] not in prepared: prepared[task['regime']] = core.prepare(m, inst)
                data = prepared[task['regime']]; identifiers = {k:task[k] for k in KEYS}
                baseline = copy.deepcopy(relaxed[key(task)])
                assert baseline['schedule'] == [data['opts'][k] for k in baseline['chosen']]
                assert baseline['metrics'] == core.metrics(m, inst, data, baseline['chosen'])
                allowed = set(baseline['metrics']['served_ids']); target = len(allowed)
                assert target == baseline['metrics']['served'] == baseline['capacity_upper']
                assert core.valid(m, inst, data, baseline['chosen'], 'joint', 0)
                passed = bool(legacy.rows_quiet(data['energies'][:,:,baseline['chosen']].sum(axis=2)
                             [m['cfg']['quiet_receiver_ids']], m['cfg'], q).all())
                assert passed == core.valid(m, inst, data, baseline['chosen'], 'joint', q)

                def check(name, record, required_q):
                    record = copy.deepcopy(record); record.update(identifiers)
                    record['quiet_seconds'] = required_q
                    assert record['schedule'] == [data['opts'][k] for k in record['chosen']]
                    assert core.valid(m, inst, data, record['chosen'], 'joint', required_q)
                    if name != 'baseline_R': assert set(record['metrics']['served_ids']) <= allowed
                    checked = independent(m, city, record, cache)
                    checked.update(check_target=name, problem_index=task['index'])
                    checks.append(checked); cf.write(json.dumps(checked)+'\n'); cf.flush()

                check('baseline_R', baseline, 0)
                candidates = [witness(m,inst,data,[],q,'empty')]
                old_candidate_log = []
                if passed:
                    candidates = [witness(m,inst,data,baseline['chosen'],q,'original_R')]
                else:
                    for name, record in [('I1_F',old[key(task)]), ('I2_F60',extra.get(key(task)))]:
                        if record is None: continue
                        assert record['schedule'] == [data['opts'][k] for k in record['chosen']]
                        selected = [k for k in record['chosen'] if data['opts'][k]['job'] in allowed]
                        ok = core.valid(m,inst,data,selected,'joint',q)
                        old_candidate_log.append(dict(source=name,chosen=selected,passed=bool(ok)))
                        if ok:
                            candidate = witness(m,inst,data,selected,q,name+'_intersection')
                            candidates.append(candidate); check(name+'_intersection',candidate,q)
                old_bounds = [('target',target), ('I1_F',old[key(task)]['capacity_upper'])]
                if key(task) in extra: old_bounds.append(('I2_F60',extra[key(task)]['capacity_upper']))
                pre_witness = choose_witness(candidates)
                pre_view = interval_view(target,passed,pre_witness,old_bounds)
                new = None
                if not passed:
                    # Same call regardless of available prior witness/bound: no reference injection.
                    new = restricted_solve(m,inst,data,allowed,q); new.update(identifiers)
                    calls += 1; check('new_returned',new,q)
                    if new['raw_milp'] is not None: check('new_raw_milp',new['raw_milp'],q)
                    h = copy.deepcopy(new)
                    h.update(chosen=new['heuristic_chosen'],
                             schedule=[data['opts'][k] for k in new['heuristic_chosen']],metrics=new['heuristic_metrics'])
                    check('new_heuristic',h,q)
                    candidate = witness(m,inst,data,new['chosen'],q,'I3_new')
                    single_view = interval_view(target,False,candidate,[('target',target),('I3_new',new['capacity_upper'])])
                    candidates.append(candidate)
                    all_bounds = old_bounds + [('I3_new',new['capacity_upper'])]
                else:
                    single_view = interval_view(target,True,pre_witness,[('target',target)])
                    all_bounds = old_bounds
                chosen = copy.deepcopy(choose_witness(candidates))
                cumulative = interval_view(target,passed,chosen,all_bounds)
                chosen['capacity_upper'] = cumulative['upper']
                chosen['capacity_certified'] = cumulative['lower'] == cumulative['upper']
                check('cumulative_witness',chosen,q)
                cost_summary = None
                if target and cumulative['lower'] == target:
                    cost_summary, customer_rows = costs(inst,baseline,chosen,m['cfg']['speed'])
                    paired_costs.extend(dict(**identifiers,problem_index=task['index'],
                        classification=cumulative['classification'],source=chosen['witness_source'],**r) for r in customer_rows)
                old_by = {s['job']:s for s in baseline['schedule']}
                new_by = {} if new is None else {s['job']:s for s in new['schedule']}
                chosen_by = {s['job']:s for s in chosen['schedule']}
                for j in inst['jobs']:
                    a,b,c = old_by.get(j['id']),new_by.get(j['id']),chosen_by.get(j['id'])
                    offered.append(dict(**identifiers,problem_index=task['index'],job=j['id'],
                        destination=j['destination_node'],release=j['release'],due=j['due'],
                        committed=j['id'] in allowed,baseline_accepted=a is not None,
                        new_called=new is not None,new_accepted=None if new is None else b is not None,
                        cumulative_accepted=c is not None,source=chosen['witness_source'],
                        old_route=None if a is None else a['route'],old_departure=None if a is None else a['departure'],
                        new_route=None if b is None else b['route'],new_departure=None if b is None else b['departure'],
                        cumulative_route=None if c is None else c['route'],
                        cumulative_departure=None if c is None else c['departure']))
                row = dict(**task,target=target,allowed_job_ids=sorted(allowed),baseline_padded_passed=passed,
                           baseline_continuous_passed=baseline['metrics']['minimum_quiet_lower_seconds'] >= q-1e-7,
                           old_candidate_log=old_candidate_log,pre_solve=pre_view,standalone=single_view,
                           cumulative=cumulative,new_result=new,cumulative_witness=chosen,costs=cost_summary)
                rows.append(row); f.write(json.dumps(row)+'\n'); f.flush()
                print(task['index'],environment,seed,task['regime'],task['condition'],
                      'target',target,'prior',pre_view['classification'],'new',single_view['classification'],
                      'cumulative',cumulative['classification'],[cumulative['lower'],cumulative['upper']],flush=True)
        assert len(rows) == len(tasks) == 6
        save(out/'all_offered_jobs.json',offered); save(out/'paired_customer_costs.json',paired_costs)
        done = dict(environment=environment,seed=seed,records=len(rows),calls=calls,checks=len(checks),
                    offered=len(offered),paired_customers=len(paired_costs),all_checks_passed=True,
                    seconds=time.perf_counter()-started)
        save(out/'completion.json',done); return done
    except Exception:
        (out/'failure.txt').write_text(traceback.format_exc()); raise

def main(stage):
    if stage == 'freeze': freeze(); return
    verify(); design = json.loads((BASE/'design.json').read_text()); cases = design['cases']
    if stage == 'first':
        done = one_case(**cases[0])
        save(BASE/'queue_state.json',dict(status='first_case_passed',completed=[done],pending=cases[1:])); return
    assert json.loads((BASE/'runs'/cases[0]['environment']/f"s{cases[0]['seed']}"/'completion.json').read_text())['all_checks_passed']
    completed, pending = [], []
    for c in cases:
        folder = BASE/'runs'/c['environment']/f"s{c['seed']}"
        if folder.exists():
            assert (folder/'completion.json').exists(), f'Partial case requires diagnosis: {folder}'
            done = json.loads((folder/'completion.json').read_text()); assert done['all_checks_passed']
            assert len((folder/'results.jsonl').read_text().splitlines()) == done['records']; completed.append(done)
        else: pending.append(c)
    save(BASE/'queue_state.json',dict(status='running',completed=completed,pending=pending))
    with ProcessPoolExecutor(max_workers=2) as pool:
        jobs = {pool.submit(one_case,**c):c for c in pending}
        try:
            for future in as_completed(jobs):
                done = future.result(); completed.append(done); pending.remove(jobs[future])
                save(BASE/'queue_state.json',dict(status='running',completed=completed,pending=pending))
        except Exception:
            for job in jobs: job.cancel()
            save(BASE/'queue_state.json',dict(status='failed',completed=completed,pending=pending,error=traceback.format_exc())); raise
    verify()
    rows = [json.loads(x) for c in cases for x in (BASE/'runs'/c['environment']/f"s{c['seed']}"/'results.jsonl').read_text().splitlines()]
    assert len(rows) == len({key(r) for r in rows}) == 180
    assert sum(r['new_result'] is not None for r in rows) == design['expected_calls']
    (BASE/'runs/raw_results.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    save(BASE/'runs/completion.json',dict(records=180,cases=len(cases),calls=sum(c['calls'] for c in completed),
          checks=sum(c['checks'] for c in completed),all_checks_passed=True))
    save(BASE/'queue_state.json',dict(status='complete',completed=completed,pending=[]))
    print('Completed all 180 fixed-customer cases',flush=True)

if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['freeze','first','full']);main(p.parse_args().stage)
