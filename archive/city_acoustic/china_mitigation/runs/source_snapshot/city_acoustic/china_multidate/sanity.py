"""Exhaustive numerical logic tests; not empirical Shanghai evidence."""
import itertools, json
import numpy as np
from evaluate import BASE, evaluate, configure, weaker, core, legacy


def fixture(kind):
    threshold=core.PREF**2*10**(45/10)
    jobs=[dict(id=j,destination_node=j,release=0,due=12) for j in range(2)]
    inst=dict(id='logic_'+kind,seed=991,n=2,regime='finite_burst',jobs=jobs)
    cfg=dict(height=60.,fleet=2,horizon=12,step=1,window=12,departure_step=1,quiet_db=45.,peak_db=60.,
        route_factor=1.2,exposure_factor=1.05,seconds=5.,objective='capacity',solver_threads=1,solver_presolve=True)
    pairs=[(0,4),(1,7)]+([(1,10)] if kind=='positive' else [])
    energy=np.zeros((32,12,len(pairs)));opts=[]
    for k,(j,t) in enumerate(pairs):
        energy[8:,t,k]=threshold*(100 if kind=='empty' else 2)
        opts.append(dict(job=j,route=0,departure=t,arrival=t+1,end=t+1,rotor_end=t+1,latency=t+1,
            exposure=float(energy[:,:,k].sum()),flight=1.,is_min_noise=True))
    resources={('job',j):[k for k,o in enumerate(opts) if o['job']==j] for j in range(2)}
    data=dict(opts=opts,energies=energy,resources=resources,upper=sum(energy[:,:,[k for k,o in enumerate(opts) if o['job']==j]].max(axis=2) for j in range(2)))
    routes={str(j):[dict(exposure_upper=opts[next(k for k,o in enumerate(opts) if o['job']==j)]['exposure'],flight_seconds=1.)] for j in range(2)}
    master=dict(cfg=cfg,receivers=[[float(i),0.] for i in range(32)],routes=routes,instances=[inst])
    return master,inst,data


def main():
    assert weaker(dict(q=0,receivers=32),dict(q=4,receivers=8))
    assert not weaker(dict(q=4,receivers=8),dict(q=2,receivers=32))
    assert not weaker(dict(q=2,receivers=32),dict(q=4,receivers=8))
    conditions=[dict(q=q,receivers=r) for q in [4,2,1] for r in [32,8]]
    reports=[]
    for kind in ['positive','loss','empty']:
        m,inst,data=fixture(kind)
        result,_=evaluate(m,inst,data,budget=5.,conditions=conditions)
        if kind=='empty':
            assert result['target']==0 and all(e['classification']=='empty' for e in result['settings'])
            reports.append(dict(kind=kind,passed=True));continue
        assert result['target']==2
        mapping=result['pool_original_indices'];A=set(result['allowed_job_ids'])
        subsets=[list(ss) for n in range(len(mapping)+1) for ss in itertools.combinations(mapping,n)]
        reference=[ss for ss in subsets if core.valid(configure(m,32),inst,data,ss,'joint',0) and set(data['opts'][k]['job'] for k in ss)==A]
        rmin=min(sum(data['opts'][k]['latency'] for k in ss) for ss in reference)
        entries=[]
        for e in result['settings']:
            mm=configure(m,e['receivers'])
            feasible=[ss for ss in subsets if core.valid(mm,inst,data,ss,'joint',e['q'])]
            count=max(map(len,feasible));iv=e['retention']
            assert iv['lower']==iv['upper']==count
            if count==2:
                exact=min(sum(data['opts'][k]['latency'] for k in ss) for ss in feasible if len(ss)==2)-rmin
                d=e['time']['cumulative']['delta']
                assert d['lower']-1e-7<=exact<=d['upper']+1e-7 and d['upper']-d['lower']<.001
                if kind=='positive' and e['q']==4 and e['receivers']==32:assert exact==3
            else:
                assert kind=='loss' and e['q']==4 and e['receivers']==32 and e['time'] is None
            entries.append(dict(q=e['q'],receivers=e['receivers'],exact_retained=count,
                exact_time_premium=None if count<2 else exact,passed=True))
        reports.append(dict(kind=kind,enumerated_subsets=len(subsets),entries=entries,passed=True))
    out=dict(passed=True,scope='Constructed numerical fixtures for evaluator logic; not observed data or performance evidence',
        incomparable_settings_checked=True,reports=reports)
    (BASE/'sanity_results.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))


if __name__=='__main__':main()
