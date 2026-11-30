"""Preregistered paired minimum-latency study on all feasible nonempty I3 cohorts."""
import argparse,hashlib,os,platform,shutil,time,traceback
from concurrent.futures import ProcessPoolExecutor,as_completed
from time_core import *

def save(p,x):p.write_text(json.dumps(x,indent=2)+'\n')

def selection():
    cohorts,_=references();background=[];selected=[];cases=[]
    for r in sorted(cohorts.values(),key=lambda r:r['index']):
        keep=r['target']>0 and r['cumulative']['lower']==r['target']
        p={k:r[k] for k in ['index']+KEYS}
        p.update(I3_classification=r['cumulative']['classification'],target=r['target'],included=keep)
        background.append(p)
        if keep:
            selected.append(p);c=dict(environment=r['environment'],seed=r['seed'])
            if c not in cases:cases.append(c)
    assert len(selected)==116 and sum(p['target'] for p in selected)==766
    assert sum(p['I3_classification']=='already_compliant' for p in selected)==52
    assert sum(p['I3_classification']=='repaired' for p in selected)==64
    return selected,cases,background

def freeze():
    assert not (BASE/'design.json').exists()
    assert json.loads((BASE/'sanity_results.json').read_text())['passed']
    assert json.loads((BASE/'code_review_gate.json').read_text())['passed']
    selected,cases,background=selection()
    save(BASE/'design.json',dict(problems=selected,cases=cases,background=background,paired_problems=116,
         calls=232,nominal_budget_seconds=BUDGET,workers=2,solver_threads=1,solver_presolve=True,
         bound_padding_seconds=BOUND_PAD,cost_tolerance_seconds=COST_TOL,
         selection='all I3 nonempty cohorts proven fully preservable; 52 already compliant + 64 repaired'))
    paths=[CITY/n for n in ['solve_city.py','check_city.py','presolve/algorithm.py','presolve/run.py',
          'coverage/run.py','ablation/common.py','interaction/interaction_core.py','fixed_customers/customer_core.py']]
    paths+=list(BASE.glob('*.py'))
    paths+=[CITY/n for n in ['fixed_customers/runs/raw_results.jsonl','fixed_customers/summary/summary.json',
           'fixed_customers/summary/customer_costs.csv','interaction/runs/raw_results.jsonl']]
    paths+=[ROOT/'data_audit/audit_continuous_quiet.py',ROOT/'refine-logs/CITY_SOUND_TIME_COST_PLAN.md']
    for env in prior.prior.ENVS:paths.extend((CITY/'unseen/inputs'/env).glob('*.json'))
    snapshot=BASE/'runs/source_snapshot';snapshot.mkdir(parents=True,exist_ok=False);hashes={}
    for p in paths:
        rel=p.relative_to(ROOT);hashes[str(rel)]=hashlib.sha256(p.read_bytes()).hexdigest()
        if p.suffix in ['.py','.md']:
            dest=snapshot/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
    save(BASE/'frozen_hashes.json',hashes)
    import scipy,numpy
    save(BASE/'runtime.json',dict(python=sys.version,executable=sys.executable,platform=platform.platform(),
         numpy=numpy.__version__,scipy=scipy.__version__,OMP_NUM_THREADS=os.environ.get('OMP_NUM_THREADS'),
         OPENBLAS_NUM_THREADS=os.environ.get('OPENBLAS_NUM_THREADS'),
         native_thread_witness=json.loads((BASE/'sanity_results.json').read_text())['native_thread_witness']))
    save(BASE/'queue_state.json',dict(status='frozen',completed=[],pending=cases))
    print(json.dumps(dict(pairs=116,calls=232,cases=len(cases),hashes=len(hashes))),flush=True)

def verify():
    for p,h in json.loads((BASE/'frozen_hashes.json').read_text()).items():
        assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h,p
    assert os.environ.get('OMP_NUM_THREADS')==os.environ.get('OPENBLAS_NUM_THREADS')=='1'

def one_case(environment,seed):
    out=BASE/'runs'/environment/f's{seed}';out.mkdir(parents=True,exist_ok=False)
    try:
        started=time.perf_counter();folder=CITY/'unseen/inputs'/environment
        original=json.loads((folder/'options.json').read_text());city=json.loads((folder/'city.json').read_text())
        tasks=[p for p in json.loads((BASE/'design.json').read_text())['problems']
               if p['environment']==environment and p['seed']==seed]
        instances={i['regime']:i for i in original['instances'] if i['seed']==seed}
        dests={str(j['destination_node']) for i in instances.values() for j in i['jobs']}
        cache={(d,k):reconstruct(original,city,r) for d,rs in original['routes'].items() if d in dests for k,r in enumerate(rs)}
        cohorts,relaxed=references();prepared={};rows=[];checks=[];offered=[];costrows=[]
        shutil.copyfile(ROOT/'refine-logs/CITY_SOUND_TIME_COST_PLAN.md',out/'protocol.md')
        with (out/'results.jsonl').open('x') as f,(out/'checks.jsonl').open('x') as cf:
            for task in tasks:
                m,q=configure(original,task['regime'],task['condition']);assert q==360
                inst=instances[task['regime']]
                assert [j['id'] for j in inst['jobs']]==list(range(inst['n']))
                if task['regime'] not in prepared:prepared[task['regime']]=core.prepare(m,inst)
                data=prepared[task['regime']];old=cohorts[key(task)];A=set(old['allowed_job_ids'])
                assert len(A)==task['target'] and A
                pool,mapping,diag=shared_pool(m,inst,data,A,q)
                order=['R','F'] if task['index']%2==0 else ['F','R']
                result=evaluate(m,inst,data,pool,mapping,A,q,relaxed[key(task)],old['cumulative_witness'],order)
                result.update(task);result.update(allowed_job_ids=sorted(A),pool_original_indices=mapping,
                    pool_options=len(mapping),pool_diagnostics=diag,
                    pool_diagnostic_coordinate_scope='A-restricted space; map using original outer restriction before screen')
                def check(name,record,required_q,full):
                    rec=copy.deepcopy(record);rec.update({k:task[k] for k in KEYS});rec['quiet_seconds']=required_q
                    assert rec['schedule']==[data['opts'][k] for k in rec['chosen']]
                    assert set(rec['chosen'])<=set(mapping)
                    ids=set(rec['metrics']['served_ids']);assert ids<=A
                    if full:assert ids==A
                    assert core.valid(m,inst,data,rec['chosen'],'joint',required_q)
                    assert rec['metrics']==core.metrics(m,inst,data,rec['chosen'])
                    checked=independent(m,city,rec,cache)
                    checked.update(problem_index=task['index'],check_target=name,time_optimality_checked=False,
                        optimality_scope='legacy count field only; this checker does not certify time optimality')
                    checks.append(checked);cf.write(json.dumps(checked)+'\n');cf.flush()
                for arm,required_q in [('R',0),('F',q)]:
                    check('old_'+arm,result['old_witnesses'][arm],required_q,True)
                    check('raw_'+arm,result['raw'][arm],required_q,False)
                    check('cumulative_'+arm,result['cumulative_witnesses'][arm],required_q,True)
                rw,fw=result['cumulative_witnesses']['R'],result['cumulative_witnesses']['F']
                costs,pairs=prior.costs(inst,rw,fw,m['cfg']['speed'])
                result['paired_witness_costs']=costs
                costrows.extend(dict(**{k:task[k] for k in ['index']+KEYS},**p) for p in pairs)
                rb={o['job']:o for o in rw['schedule']};fb={o['job']:o for o in fw['schedule']}
                rawR={o['job'] for o in result['raw']['R']['schedule']};rawF={o['job'] for o in result['raw']['F']['schedule']}
                for j in inst['jobs']:
                    a,b=rb.get(j['id']),fb.get(j['id'])
                    offered.append(dict(**{k:task[k] for k in ['index']+KEYS},job=j['id'],destination=j['destination_node'],
                        committed=j['id'] in A,R_raw_accepted=j['id'] in rawR,F_raw_accepted=j['id'] in rawF,
                        R_accepted=a is not None,F_accepted=b is not None,
                        R_route=None if a is None else a['route'],R_departure=None if a is None else a['departure'],
                        F_route=None if b is None else b['route'],F_departure=None if b is None else b['departure'],
                        R_source=rw['witness_source'],F_source=fw['witness_source']))
                rows.append(result);f.write(json.dumps(result)+'\n');f.flush()
                d=result['cumulative']['delta']
                print(task['index'],environment,seed,task['regime'],task['condition'],'A',len(A),
                      'delta',[round(d['lower'],6),round(d['upper'],6)],d['classification'],
                      'statuses',[result['raw'][a]['status'] for a in ['R','F']],flush=True)
        save(out/'all_offered_jobs.json',offered);save(out/'paired_customer_costs.json',costrows)
        done=dict(environment=environment,seed=seed,records=len(rows),calls=2*len(rows),checks=len(checks),
                  offered=len(offered),committed=len(costrows),seconds=time.perf_counter()-started,all_checks_passed=True)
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
    for c in cases:
        folder=BASE/'runs'/c['environment']/f"s{c['seed']}"
        if folder.exists():
            assert (folder/'completion.json').exists(),f'Partial case requires diagnosis: {folder}'
            d=json.loads((folder/'completion.json').read_text());assert d['all_checks_passed']
            assert len((folder/'results.jsonl').read_text().splitlines())==d['records'];completed.append(d)
        else:pending.append(c)
    save(BASE/'queue_state.json',dict(status='running',completed=completed,pending=pending))
    with ProcessPoolExecutor(max_workers=2) as pool:
        jobs={pool.submit(one_case,**c):c for c in pending}
        try:
            for future in as_completed(jobs):
                done=future.result();completed.append(done);pending.remove(jobs[future])
                save(BASE/'queue_state.json',dict(status='running',completed=completed,pending=pending))
        except Exception:
            for job in jobs:job.cancel()
            save(BASE/'queue_state.json',dict(status='failed',completed=completed,pending=pending,error=traceback.format_exc()));raise
    verify()
    rows=[json.loads(x) for c in cases for x in (BASE/'runs'/c['environment']/f"s{c['seed']}"/'results.jsonl').read_text().splitlines()]
    assert len(rows)==len({key(r) for r in rows})==116
    (BASE/'runs/raw_results.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    save(BASE/'runs/completion.json',dict(records=116,calls=232,cases=len(cases),
         checks=sum(c['checks'] for c in completed),all_checks_passed=True))
    save(BASE/'queue_state.json',dict(status='complete',completed=completed,pending=[]))
    print('Completed116 paired time-cost problems /232calls',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['freeze','first','full']);main(p.parse_args().stage)
