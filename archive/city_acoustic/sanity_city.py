"""Exhaustive checks of admission, acoustic superposition, quiet padding and policies."""
from pathlib import Path
import itertools,json,copy
import numpy as np
from solve_city import prepare,solve,valid

def main():
    cfg=dict(height=1.,speed=1.,hover=5.,turnaround=5.,fleet=2,horizon=120,step=5,window=60,
        departure_step=10,quiet_db=0.,peak_db=6.,route_factor=1.2,exposure_factor=1.05,seconds=10.)
    threshold=(20e-6)**2;routes={}
    for dest in ['10','20']:
        rs=[]
        for flight,bins,factor in [(20,5,.7),(24,6,.3)]:
            energy=np.tile(np.array([[factor],[factor*.2]])*threshold,(1,bins))
            rs.append(dict(flight_seconds=flight,arrival=flight/2+5,rotor_end=flight+5,end=flight+10,
                energy=energy.tolist(),exposure_upper=float(energy.sum()*5),edge_slots=[(dest,0),(dest,bins-1)]))
        routes[dest]=rs
    master=dict(cfg=cfg,receivers=[[0,0],[1,0]],routes=routes)
    instance=dict(id='tiny',seed=0,n=2,jobs=[dict(id=j,destination_node=10*(j+1),release=0,due=50) for j in range(2)])
    data=prepare(master,instance);opts=data['opts'];groups=[[None]+[k for k,o in enumerate(opts) if o['job']==j] for j in range(2)]
    results=[]
    for q,method in itertools.product([0,15,45],['joint','min_noise','batch']):
        feasible=[]
        for tup in itertools.product(*groups):
            chosen=[k for k in tup if k is not None]
            if valid(master,instance,data,chosen,method,q):feasible.append((-len(chosen),sum(opts[k]['latency'] for k in chosen)))
        target=min(feasible);r=solve(master,instance,data,method,q,seconds=20)
        found=(-r['metrics']['served'],r['metrics']['latency_seconds'])
        assert r['status']==0 and np.allclose(target,found),(q,method,target,found)
        results.append(dict(q=q,method=method,exhaustive_optimum=target,milp=found,status='PASS'))
    # Neither flight individually exceeds the acoustic threshold; together they do.
    k0=next(k for k,o in enumerate(opts) if o['job']==0 and o['route']==0 and o['departure']==0)
    k1=next(k for k,o in enumerate(opts) if o['job']==1 and o['route']==0 and o['departure']==10)
    assert data['energies'][:,:,k0].max()<threshold and data['energies'][:,:,k1].max()<threshold
    assert (data['energies'][:,:,k0]+data['energies'][:,:,k1]).max()>threshold
    out=Path(__file__).resolve().parent/'sanity_results.json';out.write_text(json.dumps(dict(cases=results,subthreshold_superposition='PASS'),indent=2)+'\n')
    print('Exhaustive MILP checks passed:',len(results),'; subthreshold energy superposition passed')

if __name__=='__main__':main()
