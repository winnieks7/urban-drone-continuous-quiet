"""Independent route-node reconstruction, continuous resource checks and fine-time diagnostics."""
from pathlib import Path
import json,sys,math,itertools,argparse
import numpy as np

BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent.parent/'data_audit'))
from audit_continuous_quiet import quiet_gaps,worst_quiet
PREF=20e-6

def reconstruct(master,city,route):
    cfg=master['cfg'];xy={n['id']:np.asarray(n['xy']) for n in city['nodes']};path=route['nodes']
    segments=[];t=0.
    for a,b in zip(path,path[1:]):
        d=float(np.linalg.norm(xy[b]-xy[a]))/cfg['speed']
        segments.append((t,t+d,xy[a],xy[b],master['source']['K'],tuple(sorted([a,b]))));t+=d
    segments.append((t,t+cfg['hover'],xy[path[-1]],xy[path[-1]],master['source']['hover_K'],None));t+=cfg['hover'];arrival=t
    for a,b in zip(path[::-1],path[-2::-1]):
        d=float(np.linalg.norm(xy[b]-xy[a]))/cfg['speed']
        segments.append((t,t+d,xy[a],xy[b],master['source']['K'],tuple(sorted([a,b]))));t+=d
    receivers=np.asarray(master['receivers']);C=len(receivers);dt=cfg['step'];height=cfg['height'];beta=master['source']['beta']
    bound=np.zeros((C,int(math.ceil(t/dt-1e-10))))
    # Independent interval-extremum calculation from the original node positions.
    for start,end,a,b,K,_ in segments:
        vel=(b-a)/(end-start)
        for j in range(int(start//dt),min(bound.shape[1],int(math.ceil(end/dt-1e-10)))):
            lo=max(start,j*dt);hi=min(end,(j+1)*dt)
            if hi<=lo:continue
            for c,pos in enumerate(receivers):
                tau=lo-start if np.dot(vel,vel)==0 else np.clip(np.dot(pos-a,vel)/np.dot(vel,vel),lo-start,hi-start)
                d2=float(np.sum((a+tau*vel-pos)**2))
                e=K*height**beta/(height*height+d2)**(1+beta/2)
                bound[c,j]=max(bound[c,j],e)
    assert np.allclose(bound,np.asarray(route['energy']),rtol=1e-10,atol=1e-15)
    assert abs(arrival-route['arrival'])<1e-7 and abs(t-route['rotor_end'])<1e-7
    return dict(segments=segments,upper=bound,arrival=arrival,rotor_end=t,
                flight=t-cfg['hover'],exposure=float(bound.sum()*dt))

def quiet(row,dt,horizon,window,threshold):
    intervals=[(i*dt,(i+1)*dt) for i,e in enumerate(row) if e>threshold+1e-14]
    return worst_quiet(quiet_gaps(intervals,horizon),horizon,window)[0]

def check(master,city,result,cache):
    cfg=master['cfg'];instance=next(i for i in master['instances'] if i['id']==result['instance']);P=cfg['horizon'];dt=cfg['step'];C=len(master['receivers'])
    periodic=cfg.get('periodic',False);T=2*P if periodic else P
    protected=cfg.get('quiet_receiver_ids',list(range(C)))
    receivers=np.asarray(master['receivers']);upper=np.zeros((C,T//dt));sample=np.zeros((C,T));ts=np.arange(T)+.5
    assert result['status'] in [0,1]
    fleet=[];edges={};jobs=[];latency=flight=exposurebase=flightbase=0.;hub_bins={};edge_bins={}
    def event(events,a,b):
        lo=max(0.,a);hi=min(float(T),b)
        if hi>lo:events.extend([(lo,1),(hi,-1)])
    for s in result['schedule']:
        j=s['job'];assert j not in jobs;jobs.append(j);job=instance['jobs'][j];rkey=(str(job['destination_node']),s['route']);route=cache[rkey]
        dep=s['departure'];assert dep>=job['release'] and dep%cfg['departure_step']==0
        arrival=dep+route['arrival'];end=dep+route['rotor_end']+cfg['turnaround']
        assert arrival<=job['due']+1e-7 and abs(arrival-s['arrival'])<1e-7 and abs(end-s['end'])<1e-7
        assert end-dep<P if periodic else end<=P+1e-7
        latency+=arrival-job['release'];flight+=route['flight']
        base=cache[(str(job['destination_node']),0)];exposurebase+=master['routes'][str(job['destination_node'])][0]['exposure_anchor'];flightbase+=base['flight']
        shifts=range(math.floor(-end/P)-1,math.ceil((T-dep)/P)+1) if periodic else [0]
        # Explicit repeated physical timeline, not modulo-indexed resource construction.
        for cycle in shifts:
            shift=cycle*P;start=dep+shift;finish=end+shift
            if finish<=0 or start>=T:continue
            offset=int(start//dt);left=max(0,-offset);right=min(route['upper'].shape[1],T//dt-offset)
            if right>left:upper[:,offset+left:offset+right]+=route['upper'][:,left:right]
            event(fleet,start,finish)
            for slot in {int(start//dt),int(math.floor((start+route['rotor_end']-1e-9)/dt))}:
                if 0<=slot<T//dt:hub_bins[slot]=hub_bins.get(slot,0)+1
            flight_edge_bins=set()
            for a,b,p,q,K,edge in route['segments']:
                aa=start+a;bb=start+b;select=(ts>=aa)&(ts<bb);at=ts[select]
                position=p+(at-aa)[:,None]*(q-p)/(b-a)
                d2=((receivers[:,None,:]-position[None,:,:])**2).sum(axis=2)
                sample[:,select]+=K*cfg['height']**master['source']['beta']/(cfg['height']**2+d2)**(1+master['source']['beta']/2)
                if edge is not None:
                    event(edges.setdefault(edge,[]),aa,bb)
                    lo=max(0.,aa);hi=min(float(T),bb)
                    if hi>lo:
                        for slot in range(int(lo//dt),int(math.ceil(hi/dt-1e-10))):flight_edge_bins.add((edge,slot))
            for key in flight_edge_bins:edge_bins[key]=edge_bins.get(key,0)+1
        if result['method']=='min_noise':
            assert route['exposure']<=min(v['exposure'] for (dest,_),v in cache.items() if dest==str(job['destination_node']))+1e-9
    for events,cap in [(fleet,cfg['fleet'])]+([(v,1) for v in edges.values()] if cfg.get('enforce_edge_capacity',True) else []):
        count=0
        for _,delta in sorted(events,key=lambda x:(round(x[0],7),x[1])):
            count+=delta;assert 0<=count<=cap
        assert count==0
    assert all(v<=1 for v in hub_bins.values())
    if cfg.get('enforce_edge_capacity',True):assert all(v<=1 for v in edge_bins.values())
    if result['method']=='batch':assert any(all((s['departure']-p)%120<30 for s in result['schedule']) for p in [0,30,60,90])
    if periodic:
        assert P%120==0 or result['method']!='batch'
        assert np.allclose(upper[:,:P//dt],upper[:,P//dt:],rtol=1e-12,atol=1e-14)
        assert np.allclose(sample[:,:P],sample[:,P:],rtol=1e-10,atol=1e-13)
    assert np.all(sample<=np.repeat(upper,dt,axis=1)+1e-12)
    m=result['metrics'];assert len(jobs)==m['served'] and abs(latency-m['latency_seconds'])<1e-5
    exposure=float(upper[:,:P//dt].sum()*dt)
    assert abs(exposure-m['exposure_upper_pa2_s'])<1e-9
    assert exposure<=cfg['exposure_factor']*exposurebase+1e-8 and flight<=cfg['route_factor']*flightbase+1e-6
    threshold=PREF**2*10**(cfg['quiet_db']/10);peak=PREF**2*10**(cfg['peak_db']/10)
    assert upper.max()<=peak+1e-12
    certified=[quiet(row,dt,T,cfg['window'],threshold) for row in upper]
    assert np.allclose(certified,m['quiet_continuous_lower_seconds'])
    assert min(certified[c] for c in protected)>=result['quiet_seconds']-1e-7
    if 'minimum_quiet_lower_seconds' in m:assert abs(min(certified[c] for c in protected)-m['minimum_quiet_lower_seconds'])<1e-7
    stress=[]
    for dbshift in [-3,0,3]:
        e=sample*10**(dbshift/10)
        qs=[quiet(row,1,T,cfg['window'],threshold) for row in e]
        qmin=min(qs[c] for c in protected)
        stress.append(dict(scale_db=dbshift,minimum_quiet_sample_seconds=qmin,minimum_quiet_all_receivers_seconds=min(qs),quiet_target_failed=qmin<result['quiet_seconds']-1e-7,
            peak_sample_db=None if e.max()==0 else float(10*np.log10(e.max()/PREF**2)),exposure_sample_pa2_s=float(e[:,:P].sum())))
    return dict(instance=result['instance'],method=result['method'],quiet_seconds=result['quiet_seconds'],passed=True,periodic=periodic,quiet_receiver_ids=protected,
        check_scope='feasibility and metric recomputation only; periodic cases explicitly repeated over two periods',solver_status=result['status'],optimality_certified=result['status']==0,
        objective_kind=result.get('objective_kind','lexicographic'),
        certified_minimum_quiet_seconds=min(certified[c] for c in protected),certified_all_receiver_minimum_seconds=min(certified),sample_stress=stress,
        scope='One-second midpoint diagnostics are estimates; certified quiet lower bound uses continuous per-bin maxima.')

def main(run):
    master=json.loads((BASE/'inputs/options.json').read_text());city=json.loads((BASE/'inputs/city.json').read_text())
    cache={(dest,i):reconstruct(master,city,r) for dest,rs in master['routes'].items() for i,r in enumerate(rs)}
    results=[json.loads(x) for x in (Path(run)/'results.jsonl').read_text().splitlines()]
    checks=[check(master,city,r,cache) for r in results]
    (Path(run)/'independent_checks.json').write_text(json.dumps(dict(routes_checked=len(cache),records=len(checks),checks=checks),indent=2)+'\n')
    print('Independent reconstructed route checks passed:',len(cache),'routes;',len(checks),'schedules')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);a=p.parse_args();main(a.run)
