"""Registered 36-group mitigation study; independent reconstruction of all returned schedules."""
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ProcessPoolExecutor, as_completed
import argparse
import copy
import hashlib
import importlib.util
import json
import os
import platform
import shutil
import sys
import time
import traceback

BASE = Path(__file__).resolve().parent
CITY = BASE.parent
ROOT = CITY.parent
PREVIOUS = CITY / 'china_multidate'
spec = importlib.util.spec_from_file_location('mitigation_evaluator', BASE / 'evaluate.py')
ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)


def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n')


def freeze():
    assert json.loads((BASE / 'sanity_results.json').read_text())['passed']
    assert not (BASE / 'registration.json').exists()
    inventory = json.loads((PREVIOUS / 'INVENTORY.json').read_text())
    for row in inventory['artifacts']:
        assert digest(ROOT / row['path']) == row['sha256'], row['path']
    oldreg = json.loads((PREVIOUS / 'registration.json').read_text())
    for p, h in oldreg['files'].items():
        assert digest(ROOT / p) == h, p
    old = json.loads((PREVIOUS / 'design.json').read_text())
    design = dict(created_utc=datetime.now(timezone.utc).isoformat(), cases=old['cases'],
        groups=36, protected_settings=288, new_protected_settings=216,
        variants=ev.VARIANTS, quiet_seconds=ev.QUIET, receivers=32, budget_seconds=30., workers=4,
        max_requests=540, candidate_pool='fixed M3 pool',
        exposure_budget='fixed absolute nominal-source per-original-customer anchors')
    save(BASE / 'design.json', design)
    jobs = 0; customers = 0; pools = []
    for task in design['cases']:
        oldr = json.loads((PREVIOUS / 'runs' / f"g{task['index']:02d}" / 'result.json').read_text())
        assert oldr['reference_capacity_closed'] and oldr['target'] > 0
        m = json.loads((PREVIOUS / 'inputs' / task['environment'] / 'options.json').read_text())
        inst = next(i for i in m['instances'] if i['seed'] == task['seed'])
        jobs += len(inst['jobs']); customers += oldr['target']
        pools.append(dict(group=task['index'], target=oldr['target'], options=len(oldr['pool_original_indices'])))
    save(BASE / 'input_checks.json', dict(passed=True, previous_archive_entries_unchanged=len(inventory['artifacts']),
        groups=36, distinct_task_date_samples=18, group_order_records=jobs, reference_customer_records=customers,
        fixed_groups_and_customers=True, fixed_catalogues=pools))
    paths = [ROOT / p for p in oldreg['files']]
    paths += [PREVIOUS / 'registration.json', PREVIOUS / 'INVENTORY.json']
    paths += [PREVIOUS / 'runs' / f"g{t['index']:02d}" / 'result.json' for t in design['cases']]
    paths += list(BASE.glob('*.py'))
    paths += [BASE/'design.json', BASE/'input_checks.json', BASE/'sanity_results.json', BASE/'refine-logs/EXPERIMENT_PLAN.md']
    paths += [PREVIOUS/'sanity.py']
    paths = sorted(set(paths))
    snapshot = BASE/'runs/source_snapshot'; snapshot.mkdir(parents=True, exist_ok=False)
    for p in paths:
        if p.suffix in ('.py', '.md'):
            dest = snapshot/p.relative_to(ROOT); dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(p, dest)
    import scipy
    import numpy
    save(BASE/'registration.json', dict(created_utc=datetime.now(timezone.utc).isoformat(), design=design,
        files={str(p.relative_to(ROOT)):digest(p) for p in paths},
        runtime=dict(python=sys.version, executable=sys.executable, scipy=scipy.__version__, numpy=numpy.__version__,
                     platform=platform.platform(), workers=4, threads_per_worker=1)))
    save(BASE/'queue_state.json', dict(status='frozen', completed=[], pending=design['cases']))
    print('Frozen', len(paths), 'files;', jobs, 'offered group records;', customers, 'reference-customer records', flush=True)


def verify():
    assert os.environ.get('OMP_NUM_THREADS') == os.environ.get('OPENBLAS_NUM_THREADS') == '1'
    reg = json.loads((BASE/'registration.json').read_text())
    for p, h in reg['files'].items():
        assert digest(ROOT/p) == h, p
    return reg['design']


def one_case(task):
    out = BASE/'runs'/f"g{task['index']:02d}"; out.mkdir(exist_ok=False)
    started = time.perf_counter(); save(out/'task.json', task)
    try:
        folder = PREVIOUS/'inputs'/task['environment']
        original = json.loads((folder/'options.json').read_text())
        city = json.loads((folder/'city.json').read_text())
        inst = next(i for i in original['instances'] if i['seed'] == task['seed'])
        previous = json.loads((PREVIOUS/'runs'/f"g{task['index']:02d}"/'result.json').read_text())
        needed = {str(j['destination_node']) for j in inst['jobs']}
        def progress(stage, detail):
            save(out/'progress.json', dict(stage=stage, detail=detail, elapsed_seconds=time.perf_counter()-started))
        result, targets, masters, datasets = ev.evaluate(original, inst, previous, budget=30., progress=progress)
        result.update(task); save(out/'result.json', result)
        caches = {}
        for vid in ['nominal', 'quiet3db']:
            m = masters[vid]
            caches[m['mitigation']['db']] = {(d, i):ev.reconstruct(m, city, route)
                for d, routes in m['routes'].items() if d in needed for i, route in enumerate(routes)}
        checks = []
        with (out/'checks.jsonl').open('x') as f:
            for t in targets:
                m, data = masters[t['variant']], datasets[t['variant']]
                r = copy.deepcopy(t['record'])
                r.update(environment=task['environment'], seed=task['seed'], regime=task['regime'],
                         condition=t['label'], quiet_seconds=t['q'])
                assert r['schedule'] == [data['opts'][k] for k in r['chosen']]
                assert r['metrics'] == ev.core.metrics(m, inst, data, r['chosen'])
                assert set(r['chosen']) <= set(result['pool_original_indices'])
                assert set(r['metrics']['served_ids']) <= set(result['allowed_job_ids'])
                assert ev.core.valid(m, inst, data, r['chosen'], 'joint', t['q'])
                checked = ev.independent(m, city, r, caches[m['mitigation']['db']])
                checked.update(check_target=t['label'], variant=t['variant'], source_shift_db=m['mitigation']['db'],
                               fleet=m['cfg']['fleet'], time_optimality_independently_checked=False)
                f.write(json.dumps(checked)+'\n'); f.flush(); checks.append(checked)
        done = dict(**task, all_checks_passed=True, settings=len(result['settings']), arms=len(result['arms']),
            requests=result['requests'], actual_milp_calls=result['actual_milp_calls'],
            routes_checked=sum(map(len, caches.values())), schedules_checked=len(checks), seconds=time.perf_counter()-started)
        save(out/'completion.json', done)
        print(out.name, task['environment'], task['day'], 'A', result['target'],
              [(x['variant'], x['q'], x['retention']['classification']) for x in result['settings']], flush=True)
        return done
    except Exception:
        (out/'failure.txt').write_text(traceback.format_exc()); raise


def main(stage):
    if stage == 'freeze':
        freeze(); return
    design = verify()
    if stage == 'first':
        one_case(design['cases'][0]); return
    completed, pending = [], []
    for task in design['cases']:
        folder = BASE/'runs'/f"g{task['index']:02d}"
        if folder.exists():
            assert (folder/'completion.json').exists(), f'Partial case requires diagnosis: {folder}'
            d = json.loads((folder/'completion.json').read_text()); assert d['all_checks_passed'] and d['settings'] == 8
            completed.append(d)
        else:
            pending.append(task)
    assert any(x['index'] == 0 for x in completed)
    save(BASE/'queue_state.json', dict(status='running', completed=completed, pending=pending))
    with ProcessPoolExecutor(max_workers=design['workers']) as executor:
        futures = {executor.submit(one_case, task):task for task in pending}
        try:
            for f in as_completed(futures):
                done = f.result(); completed.append(done); pending.remove(futures[f])
                save(BASE/'queue_state.json', dict(status='running', completed=completed, pending=pending))
        except Exception:
            for f in futures:
                f.cancel()
            save(BASE/'queue_state.json', dict(status='failed', completed=completed, pending=pending, error=traceback.format_exc()))
            raise
    verify(); assert len(completed) == 36
    totals = {k:sum(x[k] for x in completed) for k in ['settings','arms','requests','actual_milp_calls','routes_checked','schedules_checked']}
    assert totals['settings'] == 288 and totals['requests'] <= 540
    save(BASE/'runs/completion.json', dict(passed=True, groups=36, **totals, all_groups_independently_checked=True))
    save(BASE/'queue_state.json', dict(status='complete', completed=completed, pending=[]))
    print('Complete', totals, flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('stage', choices=['freeze','first','full'])
    main(p.parse_args().stage)
