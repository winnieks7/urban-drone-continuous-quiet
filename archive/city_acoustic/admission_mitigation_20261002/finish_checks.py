"""Finish geometry checks using the direct checker; reuse every saved solve unchanged.

The frozen runner used an older wrapper requiring capacity_upper/seed metadata.
Its solver outputs were saved before that wrapper failed. This file repairs only
the checking adapter and creates completion receipts without any optimizer call.
"""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime,timezone
import hashlib,json,time
from experiment import BASE,CITY,ROOT,M3,VARIANTS,ev,read,save
from check_city import check

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def forbidden(*args,**kwargs):raise AssertionError('Verification must not run optimization')
ev.core.solve=forbidden

def one(task):
    out=BASE/'runs'/f"g{task['index']:02d}";r=read(out/'result.json');start=time.perf_counter()
    failure=(out/'failure.txt').read_text()
    assert "KeyError: 'capacity_upper'" in failure and 'in independent' in failure
    original=read(M3/'inputs'/task['environment']/'options.json');city=read(M3/'inputs'/task['environment']/'city.json')
    inst=next(i for i in original['instances'] if i['seed']==task['seed'])
    masters={v['id']:ev.transform(original,v) for v in VARIANTS}
    data={v:ev.core.prepare(m,inst) for v,m in masters.items()}
    raws=[json.loads(l) for l in (out/'raw_solves.jsonl').read_text().splitlines()]
    for raw in raws:
        dd=data[raw['variant']]
        assert set(raw['mapping'])<=set(r['shared_physical_mapping'])
        if raw['chosen'] is None:continue
        assert set(raw['chosen'])<=set(raw['mapping'])
        objective=-len(raw['chosen']) if raw['objective']=='capacity' else sum(dd['opts'][k]['latency'] for k in raw['chosen'])
        assert abs(objective-raw['upper'])<1e-7
        if raw['lower'] is not None:assert raw['lower']<=raw['upper']+1e-7
        if raw['full']:assert {dd['opts'][k]['job'] for k in raw['chosen']}==set(r['allowed_job_ids'])
    targets=[dict(variant=a['variant'],q=a['q'],chosen=a['chosen'],source=a['label']) for a in raws if a['chosen'] is not None]
    targets += [dict(variant=e['variant'],q=e['q'],chosen=e['witness']['chosen'],source=f"{e['variant']}_q{e['q']}_final") for e in r['arms']]
    caches={};needed={str(j['destination_node']) for j in inst['jobs']}
    for vid in ['nominal','quiet3db']:
        m=masters[vid];caches[m['mitigation']['db']]={(dest,i):ev.reconstruct(m,city,route)
            for dest,routes in m['routes'].items() if dest in needed for i,route in enumerate(routes)}
    prior=out/'checks.jsonl'
    assert prior.exists() and prior.stat().st_size==0,'The frozen wrapper failed before writing a check'
    records=[]
    for t in targets:
        m=masters[t['variant']];d=data[t['variant']];ks=t['chosen']
        assert set(ks)<=set(r['shared_physical_mapping'])
        met=ev.core.metrics(m,inst,d,ks)
        assert set(met['served_ids'])<=set(r['allowed_job_ids'])
        assert ev.core.valid(m,inst,d,ks,'joint',t['q'])
        record=dict(instance=inst['id'],status=1,method='joint',quiet_seconds=t['q'],schedule=[d['opts'][k] for k in ks],metrics=met)
        verified=check(m,city,record,caches[m['mitigation']['db']]);assert verified['passed']
        verified.update(target=t,solver_status=None,optimality_certified=False,
                        solver_optimality_independently_checked=False,checker_protocol_status=1)
        records.append(verified)
    with (out/'checks_repaired.jsonl').open('x') as f:
        for a in records:f.write(json.dumps(a)+'\n')
    # Retain the originally empty check file as evidence of the adapter failure.
    done=dict(**task,arms=len(r['arms']),actual_milp_calls=r['actual_milp_calls'],requests=r['requests'],
        schedule_checks=len(records),routes_reconstructed=sum(map(len,caches.values())),all_checks_passed=True,
        check_file='checks_repaired.jsonl',verification_seconds=time.perf_counter()-start,
        repaired_check_adapter=True,solver_results_sha256=digest(out/'result.json'),raw_solves_sha256=digest(out/'raw_solves.jsonl'))
    assert done['actual_milp_calls']==sum(not a['analytic'] for a in raws)
    save(out/'completion.json',done)
    print(out.name,'verified',len(records),'checks; raw solves unchanged',flush=True)
    return done

def main():
    reg=read(BASE/'registration.json')
    assert all(digest(ROOT/p)==h for p,h in reg['files'].items())
    tasks=reg['design']['cases'];assert all((BASE/'runs'/f"g{t['index']:02d}"/'result.json').exists() for t in tasks)
    done=[]
    with ProcessPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(one,t):t for t in tasks if not (BASE/'runs'/f"g{t['index']:02d}"/'completion.json').exists()}
        for f in as_completed(futures):done.append(f.result())
    done=[read(BASE/'runs'/f"g{t['index']:02d}"/'completion.json') for t in tasks]
    assert len(done)==36 and all(x['all_checks_passed'] for x in done)
    assert all(digest(ROOT/p)==h for p,h in reg['files'].items())
    completion=dict(groups=36,arms=sum(x['arms'] for x in done),actual_milp_calls=sum(x['actual_milp_calls'] for x in done),
        requests=sum(x['requests'] for x in done),schedule_checks=sum(x['schedule_checks'] for x in done),
        routes_reconstructed=sum(x['routes_reconstructed'] for x in done),all_checks_passed=True,
        checking_adapter_repaired=True,new_solves_for_repair=0,completed_utc=datetime.now(timezone.utc).isoformat())
    save(BASE/'completion.json',completion);save(BASE/'queue_state.json',dict(completed=list(range(36)),groups=36,running=False))
    print(json.dumps(completion),flush=True)
if __name__=='__main__':main()
