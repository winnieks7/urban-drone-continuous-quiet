"""Frozen 30-case local queue; no partial case is overwritten or silently retried."""
import argparse, copy, hashlib, itertools, json, os, platform, shutil, sys, time, traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from interaction_core import *

def save(path,value): path.write_text(json.dumps(value,indent=2)+'\n')
def key(r): return tuple(r[k] for k in ['environment','seed','regime','condition'])
def full_reference():
    rows=[json.loads(x) for x in (CITY/'unseen/runs/raw_results.jsonl').read_text().splitlines()]
    rows=[r for r in rows if r['algorithm']=='C3_full' and r['condition'] in CONDITIONS]
    assert len(rows)==len({key(r) for r in rows})==180
    return {key(r):r for r in rows}

def freeze():
    assert not (BASE/'design.json').exists()
    assert json.loads((BASE/'sanity_results.json').read_text())['passed']
    assert json.loads((BASE/'code_review_gate.json').read_text())['passed']
    problems=[dict(index=i,environment=e,seed=s,regime=r,condition=c)
              for i,(e,s,r,c) in enumerate(itertools.product(ENVS,SEEDS,REGIMES,CONDITIONS))]
    cases=[dict(environment=e,seed=s) for e,s in itertools.product(ENVS,SEEDS)]
    save(BASE/'design.json',dict(problems=problems,cases=cases,calls=180,workers=2,nominal_budget_seconds=10,
         solver_threads=1,solver_presolve=True,full_reference='unseen/runs/raw_results.jsonl:C3_full only',
         scope='exploratory, previously seen instances; matched model relaxation; no timing claim'))
    snapshot=BASE/'runs/source_snapshot'; snapshot.mkdir(parents=True,exist_ok=False)
    sources=[CITY/p for p in ['solve_city.py','check_city.py','presolve/algorithm.py','presolve/run.py','coverage/run.py','ablation/common.py']]+list(BASE.glob('*.py'))
    inputs=[CITY/'unseen/runs/raw_results.jsonl',CITY/'unseen/inputs/design.json',ROOT/'refine-logs/CITY_SOUND_INTERACTION_PLAN.md',ROOT/'data_audit/audit_continuous_quiet.py']
    for e in ENVS: inputs.extend((CITY/'unseen/inputs'/e).glob('*.json'))
    hashes={}
    for p in sources+inputs:
        rel=p.relative_to(ROOT); hashes[str(rel)]=hashlib.sha256(p.read_bytes()).hexdigest()
        if p in sources or p.suffix=='.md':
            dest=snapshot/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
    save(BASE/'frozen_hashes.json',hashes)
    save(BASE/'full_reference.json',list(full_reference().values()))
    import scipy
    save(BASE/'runtime.json',dict(python=sys.version,executable=sys.executable,numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),workers=2,
         OMP_NUM_THREADS=os.environ.get('OMP_NUM_THREADS'),OPENBLAS_NUM_THREADS=os.environ.get('OPENBLAS_NUM_THREADS')))
    save(BASE/'queue_state.json',dict(status='frozen',completed=[],pending=cases))
    print('Frozen 180 matched relaxation problems',flush=True)

def verify():
    for p,h in json.loads((BASE/'frozen_hashes.json').read_text()).items():
        assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h,p
    assert os.environ.get('OMP_NUM_THREADS')==os.environ.get('OPENBLAS_NUM_THREADS')=='1'

def one_case(environment,seed):
    out=BASE/'runs'/environment/f's{seed}';out.mkdir(parents=True,exist_ok=False)
    try:
        start=time.perf_counter();folder=CITY/'unseen/inputs'/environment
        original=json.loads((folder/'options.json').read_text());city=json.loads((folder/'city.json').read_text())
        instances={i['regime']:i for i in original['instances'] if i['seed']==seed}
        dests={str(j['destination_node']) for inst in instances.values() for j in inst['jobs']}
        cache={(d,k):reconstruct(original,city,r) for d,rs in original['routes'].items() if d in dests for k,r in enumerate(rs)}
        reference=full_reference();rows=[];checks=[];offered=[];pairs=[]
        tasks=[p for p in json.loads((BASE/'design.json').read_text())['problems'] if p['environment']==environment and p['seed']==seed]
        shutil.copyfile(ROOT/'refine-logs/CITY_SOUND_INTERACTION_PLAN.md',out/'protocol.md')
        with (out/'results.jsonl').open('x') as f,(out/'checks.jsonl').open('x') as cf:
            for regime in REGIMES:
                inst=instances[regime];master,_=configure(original,regime,'q0');data=core.prepare(master,inst)
                for task in [t for t in tasks if t['regime']==regime]:
                    master,q=configure(original,regime,task['condition'])
                    full=reference[key(task)]
                    r=relax(master,inst,data,q)
                    r.update(**{k:task[k] for k in ['environment','seed','regime','condition']},problem_index=task['index'],nominal_budget_seconds=10.)
                    targets=[('relaxed_returned',r),('full_reference',full)]
                    if r['raw_milp'] is not None:
                        raw=copy.copy(r['raw_milp']);raw.update({k:r[k] for k in ['environment','regime','condition','algorithm']});targets.append(('relaxed_raw_milp',raw))
                    h=copy.copy(r);h.update(chosen=r['heuristic_chosen'],schedule=[data['opts'][k] for k in r['heuristic_chosen']],metrics=r['heuristic_metrics']);targets.append(('relaxed_heuristic',h))
                    for kind,record in targets:
                        assert record['schedule']==[data['opts'][k] for k in record['chosen']]
                        assert core.valid(master,inst,data,record['chosen'],'joint',q if kind=='full_reference' else 0)
                        checked=independent(master,city,record,cache)
                        checked.update(check_target=kind,singleton_eligibility=singleton_check(master,data,record['chosen'],r['singleton_screen']['keep_original_indices'],q))
                        checks.append(checked);cf.write(json.dumps(checked)+'\n');cf.flush()
                    d=quiet_diagnostic(master,data,r['chosen'],q)
                    d.update(continuous_target_seconds=q,continuous_failed_receivers=[c for c in master['cfg']['quiet_receiver_ids'] if r['metrics']['quiet_continuous_lower_seconds'][c]<q-1e-7])
                    d['continuous_target_passed']=not d['continuous_failed_receivers']
                    r['joint_quiet_diagnostic']=d
                    pair={k:task[k] for k in ['index','environment','seed','regime','condition']};pair.update(compare(full,r))
                    pair.update(relaxed_model_quiet_passed=d['padded_model_passed'],relaxed_continuous_quiet_passed=d['continuous_target_passed'])
                    if pair['classification']=='positive':assert not d['padded_model_passed']
                    pairs.append(pair);rows.append(r);f.write(json.dumps(r)+'\n');f.flush()
                    accepted={s['job']:s for s in r['schedule']}
                    for j in inst['jobs']:
                        a=accepted.get(j['id']);offered.append(dict(**{k:task[k] for k in ['environment','seed','regime','condition']},job=j['id'],destination=j['destination_node'],release=j['release'],due=j['due'],accepted=a is not None,route=None if a is None else a['route'],departure=None if a is None else a['departure']))
                    print(environment,seed,regime,task['condition'],pair['classification'],[pair['full_lower'],pair['full_upper']],[pair['relaxed_lower'],pair['relaxed_upper']],flush=True)
        assert len(rows)==6 and len(offered)==72
        save(out/'pairs.json',pairs);save(out/'all_offered_jobs.json',offered)
        done=dict(environment=environment,seed=seed,records=6,checks=len(checks),offered=len(offered),all_checks_passed=True,seconds=time.perf_counter()-start)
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
            done=json.loads((folder/'completion.json').read_text());assert done['records']==6 and done['all_checks_passed'];completed.append(done)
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
    assert len(rows)==len({key(r) for r in rows})==180
    (BASE/'runs/raw_results.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    save(BASE/'runs/completion.json',dict(records=180,cases=30,checks=sum(c['checks'] for c in completed),all_checks_passed=True))
    save(BASE/'queue_state.json',dict(status='complete',completed=completed,pending=[]));print('Completed 180 problems',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['freeze','first','full']);main(p.parse_args().stage)
