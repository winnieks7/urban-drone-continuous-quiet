"""One fixed-budget supplemental F solve for every original open F endpoint."""
import argparse,copy,hashlib,json,os,platform,shutil,sys,time,traceback
from concurrent.futures import ProcessPoolExecutor,as_completed
from closure_core import *

def save(p,x):p.write_text(json.dumps(x,indent=2)+'\n')
def load_refs():
    full={key(r):r for r in json.loads((CITY/'interaction/full_reference.json').read_text())}
    relaxed={key(r):r for r in [json.loads(x) for x in (CITY/'interaction/runs/raw_results.jsonl').read_text().splitlines()]}
    assert len(full)==len(relaxed)==180 and set(full)==set(relaxed)
    assert all(interval(r)[0]==interval(r)[1] for r in relaxed.values())
    return full,relaxed

def selection():
    full,_=load_refs();prior_design=json.loads((CITY/'interaction/design.json').read_text())
    selected=[p for p in prior_design['problems'] if interval(full[key(p)])[0]<interval(full[key(p)])[1]]
    assert len(selected)==50
    cases=[]
    for p in selected:
        case=dict(environment=p['environment'],seed=p['seed'])
        if case not in cases:cases.append(case)
    return selected,cases

def freeze():
    assert not (BASE/'design.json').exists()
    assert json.loads((BASE/'sanity_results.json').read_text())['passed']
    assert json.loads((BASE/'code_review_gate.json').read_text())['passed']
    selected,cases=selection()
    d=dict(problems=selected,cases=cases,method_calls=50,reference_pairs=180,nominal_budget_seconds=NOMINAL_BUDGET,
           workers=2,solver_threads=1,solver_presolve=True,selection='all original I1 F intervals with lower<upper; original index order',
           no_reference_injection=True,scope='supplemental evidence on seen instances; not an algorithm timing comparison')
    save(BASE/'design.json',d)
    files=[CITY/n for n in ['solve_city.py','check_city.py','presolve/algorithm.py','presolve/run.py','coverage/run.py','ablation/common.py','interaction/interaction_core.py']]+list(BASE.glob('*.py'))
    refs=[CITY/'interaction/full_reference.json',CITY/'interaction/runs/raw_results.jsonl',CITY/'interaction/design.json',CITY/'interaction/summary/paired_capacity.csv',ROOT/'data_audit/audit_continuous_quiet.py',ROOT/'refine-logs/CITY_SOUND_BOUND_CLOSURE_PLAN.md']
    for env in prior.ENVS:refs.extend((CITY/'unseen/inputs'/env).glob('*.json'))
    hashes={};snapshot=BASE/'runs/source_snapshot';snapshot.mkdir(parents=True,exist_ok=False)
    for p in files+refs:
        relative=p.relative_to(ROOT);hashes[str(relative)]=hashlib.sha256(p.read_bytes()).hexdigest()
        if p in files or p.suffix=='.md':
            target=snapshot/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target)
    save(BASE/'frozen_hashes.json',hashes)
    import numpy,scipy
    save(BASE/'runtime.json',dict(python=sys.version,executable=sys.executable,platform=platform.platform(),numpy=numpy.__version__,scipy=scipy.__version__,OMP_NUM_THREADS=os.environ.get('OMP_NUM_THREADS'),OPENBLAS_NUM_THREADS=os.environ.get('OPENBLAS_NUM_THREADS'),native_thread_witness=json.loads((BASE/'sanity_results.json').read_text())['native_thread_witness']))
    save(BASE/'queue_state.json',dict(status='frozen',completed=[],pending=cases))
    print(json.dumps(dict(frozen_calls=50,cases=len(cases),hashes=len(hashes))),flush=True)

def verify():
    for p,h in json.loads((BASE/'frozen_hashes.json').read_text()).items():
        assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h,p
    assert os.environ.get('OMP_NUM_THREADS')==os.environ.get('OPENBLAS_NUM_THREADS')=='1'

def one_case(environment,seed):
    out=BASE/'runs'/environment/f's{seed}';out.mkdir(parents=True,exist_ok=False)
    try:
        started=time.perf_counter();folder=CITY/'unseen/inputs'/environment
        original=json.loads((folder/'options.json').read_text());city=json.loads((folder/'city.json').read_text())
        tasks=[p for p in json.loads((BASE/'design.json').read_text())['problems'] if p['environment']==environment and p['seed']==seed]
        instances={i['regime']:i for i in original['instances'] if i['seed']==seed}
        dests={str(j['destination_node']) for inst in instances.values() for j in inst['jobs']}
        cache={(d,k):reconstruct(original,city,r) for d,rs in original['routes'].items() if d in dests for k,r in enumerate(rs)}
        full,relaxed=load_refs();rows=[];checks=[];offered=[];prepared={}
        shutil.copyfile(ROOT/'refine-logs/CITY_SOUND_BOUND_CLOSURE_PLAN.md',out/'protocol.md')
        with (out/'results.jsonl').open('x') as f,(out/'checks.jsonl').open('x') as cf:
            for task in tasks:
                m,q=configure(original,task['regime'],task['condition']);assert q==360
                inst=instances[task['regime']]
                if task['regime'] not in prepared:prepared[task['regime']]=core.prepare(m,inst)
                data=prepared[task['regime']]
                # Neither old F nor relaxed data is passed to the solver wrapper.
                r=supplemental_solve(m,inst,data,q);r.update({k:task[k] for k in KEYS});r['problem_index']=task['index']
                f.write(json.dumps(r)+'\n');f.flush();rows.append(r)
                old=full[key(task)];targets=[('new_returned',r),('old_reference',old)]
                if r['raw_milp'] is not None:
                    raw=copy.copy(r['raw_milp']);raw.update({k:r[k] for k in KEYS+['algorithm']});targets.append(('new_raw_milp',raw))
                h=copy.copy(r);h.update(chosen=r['heuristic_chosen'],schedule=[data['opts'][k] for k in r['heuristic_chosen']],metrics=r['heuristic_metrics']);targets.append(('new_heuristic',h))
                for name,record in targets:
                    assert record['schedule']==[data['opts'][k] for k in record['chosen']]
                    assert core.valid(m,inst,data,record['chosen'],'joint',q)
                    checked=independent(m,city,record,cache);checked.update(check_target=name)
                    checks.append(checked);cf.write(json.dumps(checked)+'\n');cf.flush()
                combined=combine(old,r,relaxed[key(task)])
                selected={o['job']:o for o in r['schedule']}
                for j in inst['jobs']:
                    o=selected.get(j['id']);offered.append(dict(**{k:task[k] for k in KEYS},job=j['id'],destination=j['destination_node'],release=j['release'],due=j['due'],accepted=o is not None,route=None if o is None else o['route'],departure=None if o is None else o['departure']))
                print(task['index'],environment,seed,task['regime'],task['condition'],'old',interval(old),'new',interval(r),'cumulative',(combined['full_lower'],combined['full_upper']),combined['classification'],'status',r['solver_status'],flush=True)
        assert len(rows)==len(tasks)
        save(out/'all_offered_jobs.json',offered)
        done=dict(environment=environment,seed=seed,records=len(rows),checks=len(checks),offered=len(offered),all_checks_passed=True,seconds=time.perf_counter()-started)
        save(out/'completion.json',done);return done
    except Exception:
        (out/'failure.txt').write_text(traceback.format_exc());raise

def main(stage):
    if stage=='freeze':freeze();return
    verify();design=json.loads((BASE/'design.json').read_text());cases=design['cases']
    if stage=='first':
        done=one_case(**cases[0]);save(BASE/'queue_state.json',dict(status='first_case_passed',completed=[done],pending=cases[1:]));return
    assert json.loads((BASE/'runs'/cases[0]['environment']/f"s{cases[0]['seed']}"/'completion.json').read_text())['all_checks_passed']
    completed=[];pending=[]
    for case in cases:
        folder=BASE/'runs'/case['environment']/f"s{case['seed']}"
        if folder.exists():
            assert (folder/'completion.json').exists(),f'Partial case requires diagnosis: {folder}'
            done=json.loads((folder/'completion.json').read_text());assert done['all_checks_passed']
            assert len((folder/'results.jsonl').read_text().splitlines())==done['records'];completed.append(done)
        else:pending.append(case)
    save(BASE/'queue_state.json',dict(status='running',completed=completed,pending=pending))
    with ProcessPoolExecutor(max_workers=2) as pool:
        jobs={pool.submit(one_case,**c):c for c in pending}
        try:
            for future in as_completed(jobs):
                done=future.result();completed.append(done);pending.remove(jobs[future]);save(BASE/'queue_state.json',dict(status='running',completed=completed,pending=pending))
        except Exception:
            for job in jobs:job.cancel()
            save(BASE/'queue_state.json',dict(status='failed',completed=completed,pending=pending,error=traceback.format_exc()));raise
    verify();rows=[json.loads(x) for c in cases for x in (BASE/'runs'/c['environment']/f"s{c['seed']}"/'results.jsonl').read_text().splitlines()]
    assert len(rows)==len({key(r) for r in rows})==50
    (BASE/'runs/raw_results.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    save(BASE/'runs/completion.json',dict(records=50,cases=len(cases),checks=sum(c['checks'] for c in completed),all_checks_passed=True))
    save(BASE/'queue_state.json',dict(status='complete',completed=completed,pending=[]));print('Completed 50 supplemental solves',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['freeze','first','full']);main(p.parse_args().stage)
