"""Bounded two-worker local CPU queue; exactly the registered 270 solves."""
from pathlib import Path
import sys,json,time,itertools,argparse,shutil,copy
from concurrent.futures import ProcessPoolExecutor,as_completed
BASE=Path(__file__).resolve().parent;sys.path.insert(0,str(BASE.parent))
from solve_city import prepare,solve
from check_city import reconstruct,check

def configure(original,regime,condition):
    master=original.copy();master['cfg']=copy.deepcopy(original['cfg'])
    master['cfg'].update(periodic=regime!='finite_burst',quiet_receiver_ids=list(range(8 if condition=='q6_r8' else 32)))
    return master,0 if condition=='q0' else 360

def one_case(environment,seed):
    folder=BASE/'inputs'/environment;original=json.loads((folder/'options.json').read_text());city=json.loads((folder/'city.json').read_text())
    out=BASE/'runs'/environment/f's{seed}';out.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(BASE.parent.parent/'refine-logs/CITY_SOUND_COVERAGE_PLAN.md',out/'protocol.md')
    instances=[i for i in original['instances'] if i['seed']==seed];assert len(instances)==3
    destinations={str(j['destination_node']) for j in instances[0]['jobs']}
    cache={(d,i):reconstruct(original,city,r) for d,rs in original['routes'].items() if d in destinations for i,r in enumerate(rs)}
    rows=[];checks=[];started=time.perf_counter();option_diagnostics=[]
    with (out/'results.jsonl').open('w') as f:
        for instance in instances:
            regime=instance['regime'];base,_=configure(original,regime,'q0');data=prepare(base,instance)
            counts=[sum(o['job']==j for o in data['opts']) for j in range(12)];assert min(counts)>0
            option_diagnostics.append(dict(regime=regime,options=len(data['opts']),per_job=counts,cross_period_options=sum(o['end']>base['cfg']['horizon'] for o in data['opts'])))
            for condition in ['q0','q6_r8','q6_r32']:
                master,q=configure(original,regime,condition)
                r=solve(master,instance,data,'joint',q);r.update(environment=environment,regime=regime,condition=condition,protected_count=len(master['cfg']['quiet_receiver_ids']),periodic=master['cfg']['periodic'],solver_limit_seconds=master['cfg']['seconds'])
                f.write(json.dumps(r)+'\n');f.flush();rows.append(r)
                checked=check(master,city,r,cache);checked.update(environment=environment,seed=seed,regime=regime,condition=condition);checks.append(checked)
                print(environment,seed,regime,condition,r['metrics']['served'],r['capacity_upper'],r['status'],flush=True)
    (out/'independent_checks.json').write_text(json.dumps(dict(routes_checked=len(cache),records=len(checks),checks=checks),indent=2)+'\n')
    result=dict(environment=environment,seed=seed,records=len(rows),optimal=sum(r['status']==0 for r in rows),timeouts=sum(r['status']==1 for r in rows),seconds=time.perf_counter()-started,all_checks_passed=True,options=option_diagnostics)
    (out/'completion.json').write_text(json.dumps(result,indent=2)+'\n');return result

def main(stage):
    design=json.loads((BASE/'inputs/design.json').read_text());tasks=list(itertools.product(design['environments'],design['seeds']));first=tasks[0];out=BASE/'runs';out.mkdir(exist_ok=True)
    if stage=='sanity':
        snap=out/'source_snapshot';snap.mkdir(exist_ok=False)
        for f in [BASE.parent/'solve_city.py',BASE.parent/'check_city.py',BASE.parent/'prepare_options.py',*BASE.glob('*.py')]:shutil.copyfile(f,snap/f.name)
        print(json.dumps(one_case(*first)),flush=True);return
    assert (out/first[0]/f's{first[1]}'/'completion.json').exists(),'First real case must pass before full deployment'
    with ProcessPoolExecutor(max_workers=2) as pool:
        jobs={pool.submit(one_case,*task):task for task in tasks[1:]}
        for future in as_completed(jobs):print(json.dumps(future.result()),flush=True)
    rows=[json.loads(line) for env,seed in tasks for line in (out/env/f's{seed}'/'results.jsonl').read_text().splitlines()]
    assert len(rows)==design['expected_raw_records'] and len({(r['environment'],r['seed'],r['regime'],r['condition']) for r in rows})==len(rows)
    (out/'raw_results.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    (out/'completion.json').write_text(json.dumps(dict(records=len(rows),cases=len(tasks),optimal=sum(r['status']==0 for r in rows),timeouts=sum(r['status']==1 for r in rows),all_cases_independently_checked=True),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['sanity','full']);main(p.parse_args().stage)
