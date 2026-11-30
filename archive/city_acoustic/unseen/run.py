"""Registered local two-arm unseen-demand queue. Existing partial cases are never overwritten."""
import argparse, copy, hashlib, itertools, json, os, platform, shutil, sys, time, traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from shared import BASE, CITY, ROOT, ARMS, REGIMES, CONDITIONS, configure, core, independent, reconstruct, evaluate


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def freeze():
    source = json.loads((BASE / 'inputs/design.json').read_text())
    problems = []
    for env, seed, regime, condition in itertools.product(source['environments'], source['seeds'], REGIMES, CONDITIONS):
        index = len(problems)
        problems.append(dict(index=index, environment=env, seed=seed, regime=regime, condition=condition,
                             order=ARMS[:] if index % 2 == 0 else list(reversed(ARMS))))
    design = dict(problems=problems, calls=540, workers=2, solver_threads=1, solver_presolve=True,
                  nominal_budget_seconds=10, greedy_cap_seconds=2, inputs='unseen/inputs',
                  cases=[dict(environment=e, seed=s) for e, s in itertools.product(source['environments'], source['seeds'])])
    assert not (BASE / 'design.json').exists()
    sanity = json.loads((BASE / 'sanity_results.json').read_text())
    gate = json.loads((BASE / 'code_review_gate.json').read_text())
    assert sanity['passed'] and gate['passed']
    snapshot = BASE / 'runs/source_snapshot'
    snapshot.mkdir(parents=True, exist_ok=False)
    files = [CITY / name for name in ['solve_city.py','check_city.py','prepare_options.py','coverage/run.py','coverage/build_inputs.py','presolve/algorithm.py','presolve/run.py','ablation/common.py','ablation/variants.py']] + list(BASE.glob('*.py'))
    hashes = {}
    for p in files:
        target = snapshot / p.relative_to(CITY)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, target)
        hashes[str(p.relative_to(CITY))] = hashlib.sha256(p.read_bytes()).hexdigest()
    save(BASE / 'source_hashes.json', hashes)
    inputs = [BASE / 'inputs/design.json']
    for env in source['environments']:
        inputs += list((BASE / 'inputs' / env).glob('*.json'))
    save(BASE / 'input_hashes.json', {str(p.relative_to(CITY)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs})
    save(BASE / 'design.json', design)
    import numpy, scipy
    save(BASE / 'runtime.json', dict(python=sys.version, executable=sys.executable, platform=platform.platform(),
         numpy=numpy.__version__, scipy=scipy.__version__, workers=2,
         OMP_NUM_THREADS=os.environ.get('OMP_NUM_THREADS'), OPENBLAS_NUM_THREADS=os.environ.get('OPENBLAS_NUM_THREADS'),
         native_thread_witness=sanity['native_thread_witness'], note='Native threads=1 and presolve=on observed in a SciPy-created HiGHS object; no CPU-time measurement.'))
    save(BASE / 'queue_state.json', dict(status='frozen', completed=[], pending=design['cases']))
    print('Frozen 270 unseen-demand problems / 540 method calls', flush=True)


def verify_frozen():
    for filename in ['source_hashes.json', 'input_hashes.json']:
        for path, digest in json.loads((BASE / filename).read_text()).items():
            assert hashlib.sha256((CITY / path).read_bytes()).hexdigest() == digest, path
    assert os.environ.get('OMP_NUM_THREADS') == os.environ.get('OPENBLAS_NUM_THREADS') == '1'


def one_case(environment, seed):
    out = BASE / 'runs' / environment / f's{seed}'
    out.mkdir(parents=True, exist_ok=False)
    try:
        case_started = time.perf_counter()
        folder = BASE / 'inputs' / environment
        original = json.loads((folder / 'options.json').read_text())
        city = json.loads((folder / 'city.json').read_text())
        design = json.loads((BASE / 'design.json').read_text())
        tasks = [p for p in design['problems'] if p['environment'] == environment and p['seed'] == seed]
        instances = {i['regime']: i for i in original['instances'] if i['seed'] == seed}
        dests = {str(j['destination_node']) for inst in instances.values() for j in inst['jobs']}
        cache = {(d, k): reconstruct(original, city, r) for d, rs in original['routes'].items() if d in dests for k, r in enumerate(rs)}
        cache_build_seconds = time.perf_counter() - case_started
        rows, checks, offered, prepare_times = [], [], [], []
        started = time.perf_counter()
        shutil.copyfile(ROOT / 'refine-logs/CITY_SOUND_UNSEEN_PLAN.md', out / 'protocol.md')
        with (out / 'results.jsonl').open('x') as f, (out / 'checks.jsonl').open('x') as cf:
            for regime in REGIMES:
                inst = instances[regime]
                master, _ = configure(original, regime, 'q0')
                start = time.perf_counter(); data = core.prepare(master, inst)
                prepare_times.append(dict(regime=regime, seconds=time.perf_counter() - start))
                for task in [t for t in tasks if t['regime'] == regime]:
                    condition = task['condition']; master, q = configure(original, regime, condition)
                    for position, arm in enumerate(task['order']):
                        r = evaluate(master, inst, data, q, arm, budget=10.)
                        r.update(environment=environment, regime=regime, condition=condition,
                                 protected_count=len(master['cfg']['quiet_receiver_ids']), periodic=master['cfg']['periodic'],
                                 nominal_budget_seconds=10., problem_index=task['index'], order_position=position)
                        f.write(json.dumps(r) + '\n'); f.flush(); rows.append(r)
                        targets = [('returned', r)]
                        if r.get('raw_milp') is not None:
                            raw = copy.copy(r['raw_milp']); raw.update(environment=environment, regime=regime, condition=condition, algorithm=arm)
                            targets.append(('raw_milp', raw))
                        if r.get('heuristic_chosen') is not None:
                            h = copy.copy(r); h.update(chosen=r['heuristic_chosen'], schedule=[data['opts'][k] for k in r['heuristic_chosen']], metrics=r['heuristic_metrics'])
                            targets.append(('heuristic', h))
                        for kind, record in targets:
                            checked = independent(master, city, record, cache); checked['check_target'] = kind
                            cf.write(json.dumps(checked) + '\n'); cf.flush(); checks.append(checked)
                        accepted = {s['job']: s for s in r['schedule']}
                        for job in inst['jobs']:
                            a = accepted.get(job['id'])
                            offered.append(dict(environment=environment, seed=seed, regime=regime, condition=condition, algorithm=arm,
                                job=job['id'], destination=job['destination_node'], release=job['release'], due=job['due'], accepted=a is not None,
                                departure=None if a is None else a['departure'], route=None if a is None else a['route']))
                        print(environment, seed, regime, condition, arm, r['metrics']['served'], r['capacity_upper'], r['solver_status'], round(r['pipeline_seconds'], 3), flush=True)
        assert len(rows) == 18
        save(out / 'independent_checks.json', dict(records=len(checks), checks=checks))
        save(out / 'all_offered_jobs.json', offered)
        done = dict(environment=environment, seed=seed, records=18, checks=len(checks), offered=len(offered),
                    capacity_certified=sum(r['capacity_certified'] for r in rows), seconds=time.perf_counter() - started,
                    prepare_times=prepare_times, cache_build_seconds=cache_build_seconds, total_case_seconds=time.perf_counter()-case_started, all_checks_passed=True)
        save(out / 'completion.json', done)
        return done
    except Exception:
        (out / 'failure.txt').write_text(traceback.format_exc())
        raise


def main(stage):
    if stage == 'freeze':
        freeze(); return
    verify_frozen()
    design = json.loads((BASE / 'design.json').read_text()); cases = design['cases']; first = cases[0]
    if stage == 'first':
        done = one_case(**first)
        save(BASE / 'queue_state.json', dict(status='first_case_passed', completed=[done], pending=cases[1:]))
        print(json.dumps(done), flush=True); return
    first_done = json.loads((BASE / 'runs' / first['environment'] / f"s{first['seed']}" / 'completion.json').read_text())
    assert first_done['records'] == 18 and first_done['all_checks_passed']
    completed, pending = [], []
    for case in cases:
        folder = BASE / 'runs' / case['environment'] / f"s{case['seed']}"
        if folder.exists():
            assert (folder / 'completion.json').exists(), f'Partial case requires diagnosis: {folder}'
            done = json.loads((folder / 'completion.json').read_text())
            assert done['records'] == 18 and done['all_checks_passed']
            assert len((folder / 'results.jsonl').read_text().splitlines()) == 18
            completed.append(done)
        else: pending.append(case)
    save(BASE / 'queue_state.json', dict(status='running', completed=completed, pending=pending))
    pool = ProcessPoolExecutor(max_workers=2)
    jobs = {pool.submit(one_case, **task): task for task in pending}
    try:
        for future in as_completed(jobs):
            done = future.result(); completed.append(done); pending.remove(jobs[future])
            save(BASE / 'queue_state.json', dict(status='running', completed=completed, pending=pending))
            print(json.dumps(done), flush=True)
    except Exception:
        for job in jobs: job.cancel()
        save(BASE / 'queue_state.json', dict(status='failed', completed=completed, pending=pending, error=traceback.format_exc()))
        raise
    finally: pool.shutdown(wait=True, cancel_futures=True)
    verify_frozen()
    rows = [json.loads(line) for case in cases for line in (BASE / 'runs' / case['environment'] / f"s{case['seed']}" / 'results.jsonl').read_text().splitlines()]
    assert len(rows) == 540 and len({(r['environment'], r['seed'], r['regime'], r['condition'], r['algorithm']) for r in rows}) == 540
    (BASE / 'runs/raw_results.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
    done = dict(records=540, cases=30, checks=sum(c['checks'] for c in completed), all_cases_independently_checked=True)
    save(BASE / 'runs/completion.json', done)
    save(BASE / 'queue_state.json', dict(status='complete', completed=completed, pending=[]))
    print(json.dumps(done), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('stage', choices=['freeze', 'first', 'full']); main(p.parse_args().stage)
