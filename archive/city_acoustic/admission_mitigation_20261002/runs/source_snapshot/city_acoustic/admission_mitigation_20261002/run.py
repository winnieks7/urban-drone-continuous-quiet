"""Freeze, execute and resume the complete 36-group resource experiment."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime,timezone
import argparse,copy,hashlib,json,os,shutil,sys,time,traceback
import numpy as np
import scipy
from experiment import BASE,CITY,ROOT,OPS,M3,M4,VARIANTS,QUIET,ev,read,save,evaluate

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def freeze():
    assert not (BASE/'registration.json').exists()
    assert read(BASE/'sanity_results.json')['passed']
    assert read(BASE/'input_preflight.json')['passed']
    tasks=read(M3/'design.json')['cases'];assert len(tasks)==36
    total=0;files=[BASE/'experiment.py',BASE/'run.py',BASE/'sanity.py',BASE/'sanity_results.json',BASE/'input_preflight.json',
        BASE/'refine-logs/EXPERIMENT_PLAN_20261002.md',OPS/'solver.py',OPS/'collect.py',
        M4/'evaluate.py',M3/'evaluate.py',CITY/'time_cost/time_core.py',CITY/'fixed_customers/customer_core.py',
        CITY/'solve_city.py',CITY/'check_city.py',CITY/'presolve/algorithm.py',ROOT/'data_audit/audit_continuous_quiet.py']
    for t in tasks:
        g=f"g{t['index']:02d}";op=read(OPS/'runs'/g/'result.json')
        assert op['new_acceptance']['capacity_closed'];total+=len(op['new_acceptance']['A'])
        files += [M3/'inputs'/t['environment']/'options.json',M3/'inputs'/t['environment']/'city.json',
            OPS/'runs'/g/'result.json',OPS/'summary'/f'{g}_evidence.json',OPS/'baseline_extension'/g/'result.json',
            M3/'runs'/g/'result.json',M4/'runs'/g/'result.json']
    assert total==315
    shutil.copyfile(BASE/'refine-logs/EXPERIMENT_PLAN_20261002.md',BASE/'refine-logs/EXPERIMENT_PLAN.md')
    design=dict(cases=tasks,variants=VARIANTS,quiet=QUIET,groups=36,arms=432,protected_settings=288,
        reference_customer_records=total,workers=4,budget_seconds=30.,solver_threads=1,max_new_milp_calls=540,
        original_customer_records=275,source_shift_hypothetical=True,shared_catalogue='all physical options for fixed newA')
    save(BASE/'design.json',design);files += [BASE/'design.json',BASE/'refine-logs/EXPERIMENT_PLAN.md']
    snapshot=BASE/'runs/source_snapshot';snapshot.mkdir(exist_ok=False)
    for p in set(files):
        if p.suffix in ('.py','.md'):
            dest=snapshot/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
    save(BASE/'registration.json',dict(created_utc=datetime.now(timezone.utc).isoformat(),design=design,
        files={str(p.relative_to(ROOT)):digest(p) for p in sorted(set(files))},
        runtime=dict(executable=sys.executable,python=sys.version,numpy=np.__version__,scipy=scipy.__version__,
            environment='unchanged existing local CPU venv',new_installations=False,workers=4,solver_threads=1)))
    print('Frozen',len(set(files)),'files; 36 groups; 315 customer records',flush=True)

def verify_inputs():
    reg=read(BASE/'registration.json')
    assert all(os.environ.get(k)=='1' for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'])
    for p,h in reg['files'].items():assert digest(ROOT/p)==h,p
    return reg['design']

def one(task):
    out=BASE/'runs'/f"g{task['index']:02d}";out.mkdir(exist_ok=False);save(out/'task.json',task);started=time.perf_counter()
    try:
        g=out.name;original=read(M3/'inputs'/task['environment']/'options.json');city=read(M3/'inputs'/task['environment']/'city.json')
        inst=next(i for i in original['instances'] if i['seed']==task['seed'])
        op=read(OPS/'runs'/g/'result.json');oe=read(OPS/'summary'/f'{g}_evidence.json')
        archives=[('duration',read(M3/'runs'/g/'result.json')),('mitigation',read(M4/'runs'/g/'result.json')),
                  ('policy_extension',read(OPS/'baseline_extension'/g/'result.json'))]
        r,targets,masters,datasets=evaluate(original,inst,op,oe,archives,out)
        r.update(task);save(out/'result.json',r)
        needed={str(j['destination_node']) for j in inst['jobs']};caches={}
        for vid in ['nominal','quiet3db']:
            m=masters[vid];caches[m['mitigation']['db']]={(d,i):ev.reconstruct(m,city,route)
                for d,routes in m['routes'].items() if d in needed for i,route in enumerate(routes)}
        checks=[]
        with (out/'checks.jsonl').open('x') as f:
            for target in targets:
                m=masters[target['variant']];d=datasets[target['variant']];ks=target['chosen']
                assert set(ks)<=set(r['shared_physical_mapping'])
                met=ev.core.metrics(m,inst,d,ks)
                assert set(met['served_ids'])<=set(r['allowed_job_ids'])
                assert ev.core.valid(m,inst,d,ks,'joint',target['q'])
                record=dict(instance=inst['id'],status=1,method='joint',quiet_seconds=target['q'],schedule=[d['opts'][k] for k in ks],metrics=met)
                checked=ev.independent(m,city,record,caches[m['mitigation']['db']]);assert checked['passed']
                checked.update(target=target,solver_optimality_independently_checked=False)
                f.write(json.dumps(checked)+'\n');checks.append(checked)
        done=dict(**task,seconds=time.perf_counter()-started,arms=len(r['arms']),actual_milp_calls=r['actual_milp_calls'],
            requests=r['requests'],schedule_checks=len(checks),routes_reconstructed=sum(map(len,caches.values())),all_checks_passed=True)
        save(out/'completion.json',done)
        print(g,'A',r['target'],'calls',r['actual_milp_calls'],'checks',len(checks),
              [(e['variant'],e['q'],e['retention']['classification']) for e in r['arms'] if e['q']],flush=True)
        return done
    except Exception:
        (out/'failure.txt').write_text(traceback.format_exc());raise

def main():
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['freeze','run']);args=parser.parse_args()
    if args.mode=='freeze':freeze();return
    design=verify_inputs();done=[];pending=[]
    for task in design['cases']:
        folder=BASE/'runs'/f"g{task['index']:02d}"
        if (folder/'completion.json').exists():done.append(read(folder/'completion.json'))
        else:
            assert not folder.exists(),f'Incomplete group requires inspection: {folder}'
            pending.append(task)
    with ProcessPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(one,t):t for t in pending}
        for future in as_completed(futures):
            done.append(future.result())
            save(BASE/'queue_state.json',dict(completed=sorted(d['index'] for d in done),groups=36,running=len(done)<36))
    assert len(done)==36 and all(d['all_checks_passed'] for d in done)
    verify_inputs()
    completion=dict(groups=36,arms=sum(d['arms'] for d in done),actual_milp_calls=sum(d['actual_milp_calls'] for d in done),
        requests=sum(d['requests'] for d in done),schedule_checks=sum(d['schedule_checks'] for d in done),
        routes_reconstructed=sum(d['routes_reconstructed'] for d in done),all_checks_passed=True)
    save(BASE/'completion.json',completion);print(json.dumps(completion),flush=True)
if __name__=='__main__':main()
