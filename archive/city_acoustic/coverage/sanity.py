"""Independent explicit repetition oracle and tiny exhaustive MILP correctness checks."""
from pathlib import Path
import sys,json,copy,itertools,math
import numpy as np
BASE=Path(__file__).resolve().parent;sys.path.insert(0,str(BASE.parent))
from solve_city import prepare,solve,valid,metrics
from check_city import reconstruct,check,quiet
from prepare_options import make_route

def oracle(master,instance,data,chosen,q):
    c=master['cfg'];P=c['horizon'];dt=c['step'];H=P//dt;periodic=c['periodic'];C=len(master['receivers'])
    energy=np.zeros((C,H));counts={};jobs=set();dosebase=flightbase=flight=0
    def add(key):counts[key]=counts.get(key,0)+1
    for k in chosen:
        o=data['opts'][k];j=o['job']
        if j in jobs:return False
        jobs.add(j);rs=master['routes'][str(instance['jobs'][j]['destination_node'])];r=rs[o['route']]
        dosebase+=rs[0]['exposure_upper'];flightbase+=rs[0]['flight_seconds'];flight+=r['flight_seconds']
        for cycle in (range(-3,4) if periodic else [0]):
            dep=o['departure']+cycle*P;offset=dep//dt
            for b in range(len(r['energy'][0])):
                t=offset+b
                if 0<=t<H:energy[:,t]+=np.asarray(r['energy'])[:,b]
            for t in range(offset,math.ceil((dep+r['end'])/dt-1e-10)):
                if 0<=t<H:add(('fleet',t))
            for t in {offset,math.floor((dep+r['rotor_end']-1e-9)/dt)}:
                if 0<=t<H:add(('hub',t))
            if c['enforce_edge_capacity']:
                for edge,t in r['edge_slots']:
                    if 0<=offset+t<H:add(('edge',edge,offset+t))
    if any(n>(c['fleet'] if key[0]=='fleet' else 1) for key,n in counts.items()):return False
    if energy.max()>(20e-6)**2*10**(c['peak_db']/10)+1e-14:return False
    if energy.sum()*dt>dosebase*c['exposure_factor']+1e-12 or flight>flightbase*c['route_factor']+1e-7:return False
    if q:
        W=c['window']//dt;Q=math.ceil(q/dt)+1
        for i in c['quiet_receiver_ids']:
            e=np.concatenate([energy[i]]*2) if periodic else energy[i]
            for start in range(H if periodic else H-W+1):
                allowed=e[start:start+W]<=(20e-6)**2*10**(c['quiet_db']/10)+1e-14
                if not any(all(allowed[s:s+Q]) for s in range(W-Q+1)):return False
    return True

def main():
    records=[];threshold=(20e-6)**2
    for periodic,protection,edge in itertools.product([False,True],[[0],[0,1]],[False,True]):
        cfg=dict(height=1.,speed=1.,hover=5.,turnaround=5.,fleet=2,horizon=120,step=5,window=60,departure_step=5,
            quiet_db=0.,peak_db=6.,route_factor=1.2,exposure_factor=1.05,seconds=10.,objective='capacity',enforce_edge_capacity=edge,periodic=periodic,quiet_receiver_ids=protection)
        routes={}
        for j in range(3):
            routes[str(j)]=[]
            for flight,bins,factor in [(20,5,.7),(24,6,.3)]:
                e=np.tile(np.asarray([[factor],[1.4*factor/.7]])*threshold,(1,bins))
                routes[str(j)].append(dict(flight_seconds=flight,arrival=flight/2+5,rotor_end=flight+5,end=flight+10,energy=e.tolist(),exposure_upper=float(e.sum()*5),edge_slots=[('shared',t) for t in range(1,bins)]))
        instance=dict(id='tiny',seed=0,n=3,jobs=[dict(id=j,destination_node=j,release=rel,due=rel+25) for j,rel in enumerate([0,85,110])])
        master=dict(cfg=cfg,receivers=[[0,0],[1,0]],routes=routes);data=prepare(master,instance)
        groups=[[None]+[k for k,o in enumerate(data['opts']) if o['job']==j] for j in range(3)]
        allchoices=[[k for k in tup if k is not None] for tup in itertools.product(*groups)]
        for q in [0,15,25]:
            decisions=[oracle(master,instance,data,chosen,q) for chosen in allchoices]
            assert decisions==[valid(master,instance,data,chosen,'joint',q) for chosen in allchoices]
            best=max(len(ch) for ch,ok in zip(allchoices,decisions) if ok);r=solve(master,instance,data,'joint',q)
            assert r['status']==0 and r['metrics']['served']==r['capacity_upper']==best
            records.append(dict(periodic=periodic,protected=protection,edge=edge,q=q,exhaustive=best,choices=len(allchoices),passed=True))
    # An actual finite-boundary false reassurance: quiet is 50 s finite, 22.5 s cyclic.
    row=np.zeros(24);row[0]=2*threshold;row[-2:]=2*threshold
    finite=quiet(row,5,120,60,threshold);cyclic=quiet(np.tile(row,2),5,240,60,threshold)
    assert abs(finite-50)<1e-9 and abs(cyclic-22.5)<1e-9
    # A real geometric route, depart after the nominal period and return in the next.
    cfg=dict(height=1.,speed=1.,hover=5.,turnaround=5.,fleet=2,horizon=120,step=5,window=60,departure_step=5,
        quiet_db=0.,peak_db=40.,route_factor=1.2,exposure_factor=1.05,seconds=10.,objective='capacity',enforce_edge_capacity=True,periodic=True,quiet_receiver_ids=[0])
    xy={0:[0.,0.],1:[8.,0.]};receivers=np.asarray([[0.,1.],[8.,1.]])
    r=make_route([0,1],xy,receivers,threshold,threshold,0.,cfg)
    instance=dict(id='geometry_wrap',seed=0,n=1,jobs=[dict(id=0,destination_node=1,release=125,due=145)])
    master=dict(cfg=cfg,receivers=receivers.tolist(),source=dict(K=threshold,hover_K=threshold,beta=0.),routes={'1':[r]},instances=[instance]);city=dict(nodes=[dict(id=k,xy=v) for k,v in xy.items()])
    data=prepare(master,instance);result=solve(master,instance,data,'joint',15);assert result['metrics']['served']==1
    cache={('1',0):reconstruct(master,city,r)};checked=check(master,city,result,cache)
    report=dict(records=len(records),exhaustive=records,finite_boundary_quiet=finite,periodic_boundary_quiet=cyclic,geometric_wrap_check=checked,passed=True)
    (BASE/'sanity_results.json').write_text(json.dumps(report,indent=2)+'\n');print('Passed',len(records),'independent-oracle exhaustive cases, finite/cyclic boundary contrast, and geometric wrap reconstruction')

if __name__=='__main__':main()
