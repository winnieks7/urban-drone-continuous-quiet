"""Enumerated constructed tests; no empirical paper conclusions come from these."""
import itertools, json
import numpy as np
from solver import BASE, core, solve, BATCH_LIBRARY, minimum_routes


def fixture():
    threshold = core.PREF**2*10**4.5
    cfg = dict(step=30,horizon=720,window=180,quiet_db=45.,peak_db=60.,fleet=1,
               quiet_receiver_ids=[0],exposure_factor=1.5,route_factor=1.2,periodic=False)
    inst = dict(n=2,id='constructed',seed=177,jobs=[dict(destination_node=j,release=0,due=720) for j in range(2)])
    pairs = [(0,0,0),(0,1,30),(0,0,180),(1,0,30),(1,1,30),(1,0,120)]
    E = np.zeros((1,24,6)); opts=[]; resources={('job',0):[],('job',1):[]}
    for k,(j,r,d) in enumerate(pairs):
        E[0,d//30,k] = threshold*(2 if r==0 else 1.2)
        opts.append(dict(job=j,route=r,departure=d,arrival=d+20,end=d+30,latency=d+20,
                         rotor_end=d+20,exposure=float(E[:,:,k].sum()*30),flight=20.,is_min_noise=r==1))
        resources[('job',j)].append(k);resources.setdefault(('fleet',d//30),[]).append(k)
    routes={str(j):[dict(exposure_upper=threshold*60,flight_seconds=20.),
                    dict(exposure_upper=threshold*36,flight_seconds=20.)] for j in range(2)}
    m=dict(cfg=cfg,receivers=[[0,0]],routes=routes)
    env=[E[:,:,[k for k,o in enumerate(opts) if o['job']==j]].max(axis=2) for j in range(2)]
    data=dict(opts=opts,energies=E,resources=resources,upper=np.maximum(*env))
    return m,inst,data


def main():
    m,i,d=fixture(); reports=[]
    for policy,q,objective,full in itertools.product(['joint','route_first','batch','exposure'],[0,60,120],['time','exposure','capacity'],[True,False]):
        if (objective=='capacity') == full:continue
        tc=150. if policy=='exposure' and full else None
        subsets=[]
        for n in range(3):
            for ss in itertools.combinations(range(6),n):
                jobs=[d['opts'][k]['job'] for k in ss]
                if full and set(jobs)!={0,1}:continue
                if not core.valid(m,i,d,ss,'joint',q):continue
                if policy=='route_first' and any(d['opts'][k]['route']!=1 for k in ss):continue
                if policy=='batch' and not any(all((d['opts'][k]['departure']-p)%L<w for k in ss) for L,w,p in BATCH_LIBRARY):continue
                if tc is not None and sum(d['opts'][k]['latency'] for k in ss)>tc:continue
                subsets.append(ss)
        raw=solve(m,i,d,{0,1},policy,q,objective,5.,tc,full=full)
        if not subsets:assert raw['status']==2 and raw['chosen'] is None
        else:
            fun=lambda ss:sum(d['opts'][k]['latency'] if objective=='time' else d['opts'][k]['exposure'] if objective=='exposure' else -1 for k in ss)
            exact=min(map(fun,subsets)); assert raw['status']==0
            assert abs(raw['upper']-exact)<1e-7
            assert raw['lower']<=exact+1e-8 and exact-raw['lower']<.001
        reports.append(dict(policy=policy,q=q,objective=objective,full=full,passed=True))
    raw=solve(m,i,d,{0,1},'joint',0,'time',5.,exposure_cap=0.,full=True)
    assert raw['status']==2
    report=dict(passed=True,enumerated_comparisons=len(reports),reports=reports,
                infeasible_exposure_cap_checked=True,batch_library_size=len(BATCH_LIBRARY),
                scope='Constructed exhaustive logic tests, not Shanghai results')
    (BASE/'sanity_results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='reports'}))


if __name__=='__main__':main()
