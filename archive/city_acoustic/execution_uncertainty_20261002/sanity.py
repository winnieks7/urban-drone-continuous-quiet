"""Exhaustive fixed-customer tests for the anchored perturbation model."""
import itertools
import numpy as np
from experiment import BASE,core,solver,save

def main():
    reports=[]
    for seed in range(6):
        rng=np.random.default_rng(9200+seed)
        E=rng.choice([0.,4e-6,14e-6],size=(2,8,4),p=[.7,.2,.1])
        for scale in [1.,10**(.2/10),10**(.1),10**(.3)]:
            energy=E*scale;opts=[dict(job=k//2,route=k%2,departure=(k%2)*10,arrival=10+k%2*10,end=15+k%2*10,
                latency=10+k%2*10,flight=10.,exposure=float(energy[:,:,k].sum()*5)) for k in range(4)]
            resources={('job',0):[0,1],('job',1):[2,3],('hub',0):[0,2],('fleet',0):[0,1,2,3]}
            inst=dict(n=2,jobs=[dict(destination_node=0),dict(destination_node=1)])
            m=dict(cfg=dict(fleet=2,step=5,horizon=40,window=20,quiet_db=45.,peak_db=60.,
                quiet_receiver_ids=[0,1],exposure_factor=1.05,route_factor=1.2,periodic=False),
                receivers=[[0,0],[1,0]],routes={str(j):[dict(exposure_anchor=.00035,exposure_upper=.00035*scale,flight_seconds=10.)] for j in range(2)})
            data=dict(opts=opts,energies=energy,resources=resources,upper=energy[:,:,:2].max(axis=2)+energy[:,:,2:].max(axis=2))
            for q in [0,5]:
                feasible=[list(ks) for ks in itertools.product([0,1],[2,3]) if core.valid(m,inst,data,list(ks),'joint',q)]
                reduced,keep,_=solver.screening.screen(m,inst,data,q)
                assert all(set(ks)<=set(keep) for ks in feasible)
                raw=solver.solve(m,inst,reduced,[0,1],'joint',q,'time',3.,full=True)
                if feasible:
                    optimum=min(sum(opts[k]['latency'] for k in ks) for ks in feasible)
                    assert raw['status']==0 and abs(raw['upper']-optimum)<1e-8
                    chosen=[int(keep[k]) for k in raw['chosen']];assert core.valid(m,inst,data,chosen,'joint',q)
                else:assert raw['status']==2
                reports.append(dict(seed=seed,scale=scale,q=q,feasible=len(feasible),status=raw['status']))
    assert len(reports)==48
    save(BASE/'sanity_results.json',dict(passed=True,exhaustive_configs=48,absolute_anchors=True,screening_necessary=True,reports=reports))
    print('48 exhaustive model comparisons passed')

if __name__=='__main__':main()
