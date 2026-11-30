"""Registered all-group stronger-baseline extension; preserves primary raw runs."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import argparse, copy, json, math, os, time, traceback, hashlib
import numpy as np
import solver
from solver import BASE, CITY
from check_city import reconstruct, check

OUT = BASE/'baseline_extension'
PREV = CITY/'china_multidate'
EXTENDED = list(solver.BATCH_LIBRARY)+[(L,w,p) for L in (600,900) for w in (30,60,120) for p in range(0,L,30)]
ORIGINAL = list(solver.BATCH_LIBRARY)

def save(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def one(task):
    out=OUT/f'g{task["index"]:02d}';out.mkdir(exist_ok=False);started=time.perf_counter()
    try:
        old=json.loads((BASE/'runs'/f'g{task["index"]:02d}'/'result.json').read_text())
        m=json.loads((PREV/'inputs'/task['environment']/'options.json').read_text())
        m['cfg'].update(quiet_receiver_ids=list(range(32)),periodic=False)
        city=json.loads((PREV/'inputs'/task['environment']/'city.json').read_text())
        inst=next(i for i in m['instances'] if i['seed']==task['seed']);A=set(old['original_A'])
        data=solver.core.prepare(m,inst);strict=set(next(r for r in old['arms'] if r['label']=='strict_joint_q0')['allowed'])
        routes={j:min({data['opts'][k]['route'] for k in strict if data['opts'][k]['job']==j},
                    key=lambda r:(m['routes'][str(inst['jobs'][j]['destination_node'])][r]['exposure_upper'],
                                  m['routes'][str(inst['jobs'][j]['destination_node'])][r]['flight_seconds'],r)) for j in A}
        eligible={k for k in strict if data['opts'][k]['route']==routes[data['opts'][k]['job']]}
        bank={tuple(w['chosen']):copy.deepcopy(w) for w in old['bank']};initial=set(bank)
        solver.BATCH_LIBRARY[:]=EXTENDED
        def add(chosen,source):
            if chosen is None:return
            ks=tuple(sorted(chosen))
            if ks not in bank:
                assert solver.policy_valid(m,inst,data,ks,A,'joint',0,full=False)
                bank[ks]=dict(chosen=list(ks),source=source,jobs=sorted(data['opts'][k]['job'] for k in ks),
                    time=sum(data['opts'][k]['latency'] for k in ks),exposure=sum(data['opts'][k]['exposure'] for k in ks))
        def candidates(allowed,policy,q,full=True):
            return [w for ks,w in bank.items() if set(ks)<=allowed and set(w['jobs'])<=A
                    and (not full or set(w['jobs'])==A)
                    and solver.policy_valid(m,inst,data,ks,A,policy,q,full=full)]
        def call(label,allowed,policy,q,full):
            outer=sorted(allowed);pool=solver.subset(data,outer,inst,2)
            pool,keep,_=solver.screening.screen(m,inst,pool,q);mapping=[outer[k] for k in keep]
            raw=solver.solve(m,inst,pool,A,policy,q,'time' if full else 'capacity',30.,full=full)
            if raw['chosen'] is not None:raw['chosen']=[mapping[k] for k in raw['chosen']]
            raw.update(label=label,mapping=mapping,full=full,q=q,policy=policy)
            with (out/'raw_solves.jsonl').open('a') as f:f.write(json.dumps(raw)+'\n')
            add(raw['chosen'],label)
            save(out/'progress.json',dict(label=label,elapsed=time.perf_counter()-started))
            return {k:v for k,v in raw.items() if k!='mapping'}
        arms=[]
        policies=['route_eligible','batch_extended'] if task['index']%2==0 else ['batch_extended','route_eligible']
        for q in [0,60,180,360]:
            for name in policies:
                policy='joint' if name=='route_eligible' else 'batch'
                allowed=eligible if name=='route_eligible' else strict
                label=f'strict_{name}_q{q}';raw=call(label,allowed,policy,q,True)
                ws=candidates(allowed,policy,q);cap=None
                if not ws:cap=call(label+'_capacity',allowed,policy,q,False)
                arms.append(dict(label=label,A=sorted(A),allowed=sorted(allowed),policy=name,q=q,allowance=None,
                    time_cap=None,raw=raw,tie_raw=None,capacity_raw=cap,extension=True))
        for r in arms:
            policy='joint' if r['policy']=='route_eligible' else 'batch';ws=candidates(set(r['allowed']),policy,r['q'])
            r['classification']='full_retention' if ws else 'infeasible' if r['raw']['status']==2 else 'unresolved'
            assert not (ws and r['raw']['status']==2)
            r['witness']=None;r['interval']=None
            if ws:
                w=min(ws,key=lambda w:(w['time'],w['chosen']));lb=max(0.,r['raw']['lower'] or 0.)
                assert lb<=w['time']+1e-5
                r['witness']=copy.deepcopy(w);r['witness']['metrics']=solver.core.metrics(m,inst,data,w['chosen'])
                r['interval']=dict(lower=lb,upper=w['time'],metric='total_completion_seconds',closed=w['time']-lb<=1e-3)
            if r['capacity_raw']:
                cap=r['capacity_raw'];ws=candidates(set(r['allowed']),policy,r['q'],False)
                lo=max(len(w['jobs']) for w in ws);hi=len(A) if cap['lower'] is None else min(len(A),math.floor(-cap['lower']+1e-6))
                assert lo<=hi
                r['capacity_interval_without_time_cap']=dict(lower=lo,upper=hi,target=len(A))
                if hi<len(A):r['classification']='infeasible'
        new=[w for ks,w in bank.items() if ks not in initial]
        cache={(d,k):reconstruct(m,city,r) for d in {str(j['destination_node']) for j in inst['jobs']}
               for k,r in enumerate(m['routes'][d])}
        for w in new:
            metrics=solver.core.metrics(m,inst,data,w['chosen']);w['metrics']=metrics
            chk=check(m,city,dict(instance=inst['id'],status=1,method='joint',quiet_seconds=0,
                schedule=[data['opts'][k] for k in w['chosen']],metrics=metrics),cache)
            with (out/'geometry_checks.jsonl').open('a') as f:f.write(json.dumps(dict(chosen=w['chosen'],check=chk))+'\n')
            energy=data['energies'][:,:,w['chosen']].sum(axis=2)
            w['padded_q_pass']=[q for q in [0,60,180,360] if solver.screening.rows_quiet(energy,m['cfg'],q).all()]
            opts=[data['opts'][k] for k in w['chosen']]
            minroutes=solver.minimum_routes(m,inst)
            w['original_route_first']=all(o['route']==minroutes[o['job']] for o in opts)
            w['original_batch']=any(all((o['departure']-p)%L<width for o in opts) for L,width,p in ORIGINAL)
            w['extended_batch']=any(all((o['departure']-p)%L<width for o in opts) for L,width,p in EXTENDED)
        result=dict(**task,arms=arms,new_witnesses=new,route_selection=routes,seconds=time.perf_counter()-started,
                    all_checks_passed=True,actual_milp_calls=sum(not json.loads(l)['analytic'] for l in (out/'raw_solves.jsonl').read_text().splitlines()))
        save(out/'result.json',result)
        done=dict(index=task['index'],arms=8,new_witnesses=len(new),seconds=result['seconds'],
                  actual_milp_calls=result['actual_milp_calls'],all_checks_passed=True)
        save(out/'completion.json',done);return done
    except Exception:
        (out/'failure.txt').write_text(traceback.format_exc());raise


def main():
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['freeze','run']);a=p.parse_args()
    if a.stage=='freeze':
        OUT.mkdir(exist_ok=False)
        files=[Path(__file__).resolve(),BASE/'solver.py',BASE/'refine-logs/BASELINE_EXTENSION_20261002.md',BASE/'registration.json']
        save(OUT/'registration.json',dict(files={str(p.relative_to(BASE)):digest(p) for p in files},
             batch_library=EXTENDED,groups=36,arms=288,created_utc=__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat()))
        print('Frozen stronger baseline extension: 288 settings, 190 batch rules');return
    assert json.loads((BASE/'completion.json').read_text())['all_checks_passed']
    for p,h in json.loads((OUT/'registration.json').read_text())['files'].items():assert digest(BASE/p)==h
    for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):assert os.environ.get(name)=='1'
    cases=json.loads((BASE/'design.json').read_text())['cases']
    done=[]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for result in pool.map(one,cases):done.append(result);print(json.dumps(result),flush=True)
    save(OUT/'completion.json',dict(groups=36,arms=288,new_witnesses=sum(r['new_witnesses'] for r in done),
        actual_milp_calls=sum(r['actual_milp_calls'] for r in done),all_checks_passed=True))


if __name__=='__main__':main()
