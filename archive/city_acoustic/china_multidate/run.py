"""Durable four-worker queue for the frozen 36 Shanghai groups."""
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ProcessPoolExecutor,as_completed
import argparse,copy,hashlib,json,os,platform,shutil,sys,time,traceback
from evaluate import BASE,CITY,core,configure,independent,reconstruct,evaluate
ROOT=CITY.parent
def save(p,x):
    t=p.with_suffix(p.suffix+'.tmp');t.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n');t.replace(p)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def freeze():
    assert not (BASE/'registration.json').exists()
    assert json.loads((BASE/'sanity_results.json').read_text())['passed']
    assert json.loads((BASE/'input_checks.json').read_text())['passed']
    design=json.loads((BASE/'design.json').read_text())
    paths=list(BASE.glob('*.py'))+list((BASE/'inputs').rglob('*.json'))+[BASE/'design.json',BASE/'input_diagnostics.json',BASE/'input_checks.json',BASE/'sanity_results.json',BASE/'refine-logs/EXPERIMENT_PLAN.md']
    paths+=[CITY/x for x in ['prepare_options.py','unseen/build_inputs.py','solve_city.py','check_city.py','time_cost/time_core.py',
        'fixed_customers/customer_core.py','interaction/interaction_core.py','presolve/algorithm.py','presolve/run.py','coverage/run.py','ablation/common.py']]
    paths+=[ROOT/'data_audit/audit_continuous_quiet.py']
    paths+= [CITY/'china_scene/INVENTORY.json']
    hashes={str(p.relative_to(ROOT)):digest(p) for p in sorted(set(paths))}
    snapshot=BASE/'runs/source_snapshot';snapshot.mkdir(parents=True,exist_ok=False)
    for p in paths:
        if p.suffix in {'.py','.md'}:
            t=snapshot/p.relative_to(ROOT);t.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,t)
    import numpy,scipy
    save(BASE/'registration.json',dict(created_utc=datetime.now(timezone.utc).isoformat(),design=design,files=hashes,
        runtime=dict(python=sys.version,executable=sys.executable,numpy=numpy.__version__,scipy=scipy.__version__,platform=platform.platform(),workers=4,threads_per_worker=1)))
    save(BASE/'queue_state.json',dict(status='frozen',completed=[],pending=design['cases']))
    print('Frozen',len(hashes),'files; 36 groups, 216 settings.',flush=True)


def verify():
    assert os.environ.get('OMP_NUM_THREADS')==os.environ.get('OPENBLAS_NUM_THREADS')=='1'
    reg=json.loads((BASE/'registration.json').read_text())
    for path,h in reg['files'].items():assert digest(ROOT/path)==h,path
    return reg['design']


def one_case(task):
    name=f"g{task['index']:02d}";out=BASE/'runs'/name;out.mkdir(exist_ok=False)
    started=time.perf_counter();save(out/'task.json',task)
    try:
        folder=BASE/'inputs'/task['environment'];m=json.loads((folder/'options.json').read_text());city=json.loads((folder/'city.json').read_text())
        inst=next(i for i in m['instances'] if i['seed']==task['seed']);needed={str(j['destination_node']) for j in inst['jobs']}
        cache={(d,k):reconstruct(m,city,r) for d,rr in m['routes'].items() if d in needed for k,r in enumerate(rr)}
        data=core.prepare(configure(m,32),inst)
        def progress(stage,detail):
            save(out/'progress.json',dict(stage=stage,detail=detail,elapsed_seconds=time.perf_counter()-started))
        design=json.loads((BASE/'design.json').read_text())
        result,targets=evaluate(m,inst,data,budget=design['budget_seconds'],conditions=design['conditions'],progress=progress)
        result.update(task);save(out/'result.json',result)
        checks=[]
        with (out/'checks.jsonl').open('x') as f:
            for t in targets:
                mm=configure(m,t['receivers']);record=copy.deepcopy(t['record'])
                record.update(environment=task['environment'],seed=task['seed'],regime=task['regime'],condition=f"q{t['q']}_r{t['receivers']}",quiet_seconds=t['q'])
                assert record['schedule']==[data['opts'][k] for k in record['chosen']]
                assert record['metrics']==core.metrics(mm,inst,data,record['chosen'])
                assert core.valid(mm,inst,data,record['chosen'],'joint',t['q'])
                if not t['label'].startswith('R_capacity'):
                    assert set(record['metrics']['served_ids'])<=set(result['allowed_job_ids'])
                    assert set(record['chosen'])<=set(result['pool_original_indices'])
                checked=independent(mm,city,record,cache)
                checked.update(check_target=t['label'],group=task['index'],time_optimality_independently_checked=False)
                f.write(json.dumps(checked)+'\n');f.flush();checks.append(checked)
        done=dict(**task,all_checks_passed=True,settings=len(result['settings']),requests=result['requests'],
            actual_milp_calls=result['actual_milp_calls'],routes_checked=len(cache),schedules_checked=len(checks),seconds=time.perf_counter()-started)
        save(out/'completion.json',done)
        print(name,task['environment'],task['day'],'A',result['target'],
            [(e['q'],e['receivers'],e['classification'],None if e['time'] is None else e['time']['cumulative']['delta']['classification']) for e in result['settings']],flush=True)
        return done
    except Exception:
        (out/'failure.txt').write_text(traceback.format_exc());raise


def main(stage):
    if stage=='freeze':freeze();return
    design=verify();tasks=design['cases']
    if stage=='first':one_case(tasks[0]);return
    done=[];pending=[]
    for task in tasks:
        out=BASE/'runs'/f"g{task['index']:02d}"
        if out.exists():
            assert (out/'completion.json').exists(),f'Partial case requires diagnosis: {out}'
            d=json.loads((out/'completion.json').read_text());assert d['all_checks_passed'] and d['settings']==6;done.append(d)
        else:pending.append(task)
    assert any(d['index']==0 for d in done),'First group must pass before full queue'
    save(BASE/'queue_state.json',dict(status='running',completed=done,pending=pending))
    with ProcessPoolExecutor(max_workers=design['workers']) as pool:
        futures={pool.submit(one_case,t):t for t in pending}
        try:
            for f in as_completed(futures):
                d=f.result();done.append(d);pending.remove(futures[f]);save(BASE/'queue_state.json',dict(status='running',completed=done,pending=pending))
        except Exception:
            for f in futures:f.cancel()
            save(BASE/'queue_state.json',dict(status='failed',completed=done,pending=pending,error=traceback.format_exc()));raise
    verify();assert len(done)==36
    totals={k:sum(d[k] for d in done) for k in ['settings','requests','actual_milp_calls','routes_checked','schedules_checked']}
    assert totals['settings']==216 and totals['requests']<=504
    save(BASE/'runs/completion.json',dict(passed=True,groups=36,**totals,all_groups_independently_checked=True))
    save(BASE/'queue_state.json',dict(status='complete',completed=done,pending=[]))
    print('Completed all Shanghai groups',totals,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['freeze','first','full']);main(p.parse_args().stage)
