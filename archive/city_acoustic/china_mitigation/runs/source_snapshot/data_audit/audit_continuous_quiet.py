"""Exact geometric footprint and arbitrary-start quiet-window audit, not acoustics."""
from pathlib import Path
import json
import csv
import math
import itertools
import numpy as np

BASE=Path(__file__).resolve().parent
RUN=BASE.parent/'pilot/runs/quiet_capacity_shortest_anchor_v1'

def merge(intervals):
    out=[]
    for a,b in sorted(intervals,key=lambda pair: (pair[0],pair[1])):
        if b-a <= 1e-9:  # isolated tangencies have zero duration
            continue
        if out and a<=out[-1][1]+1e-9:
            out[-1][1]=max(b,out[-1][1])
        else:
            out.append([a,b])
    return out

def segment_interval(a,b,c,radius,start,duration):
    a=np.asarray(a,dtype=float)-c;d=np.asarray(b,dtype=float)-c-a
    A=float(d@d);C=float(a@a-radius**2)
    if A<1e-12:
        return [(start,start+duration)] if C<=1e-8 else []
    B=2*float(a@d);discriminant=B*B-4*A*C
    if discriminant<=0:
        return []
    root=math.sqrt(discriminant)
    lo=max(0.,(-B-root)/(2*A));hi=min(1.,(-B+root)/(2*A))
    return [(start+lo*duration,start+hi*duration)] if hi>lo else []

def quiet_gaps(intervals,horizon):
    end=0.;gaps=[]
    for a,b in merge(intervals):
        if a>end:gaps.append((end,a))
        end=max(end,b)
    if end<horizon:gaps.append((end,horizon))
    return gaps

def values(gaps,starts,window):
    starts=np.asarray(starts,float)
    if not gaps:return np.zeros(len(starts))
    a,b=np.asarray(gaps).T
    return np.maximum(0,np.minimum(b[:,None],starts[None,:]+window)
                      -np.maximum(a[:,None],starts[None,:])).max(axis=0)

def worst_quiet(gaps,horizon,window):
    """All breakpoints plus intersections of possible +1 and -1 branches.

    A quiet gap [a,b] contributes max(0,min(b,s+W)-max(a,s)).
    Between a-W,b-W,a,b its slope is -1,0,+1. The maximum
    of these branches is convex on each shared segment; its minimum
    is at a boundary or an intersection of a rising and falling branch.
    Intersections with a constant create flat minima whose adjacent
    boundary or rising/falling intersection is already covered.
    """
    if not gaps:return 0.,0.
    candidates=[0.,horizon-window]
    for a,b in gaps:candidates.extend([a-window,b-window,a,b])
    candidates.extend((b+a-window)/2 for _,b in gaps for a,_ in gaps)
    candidates=np.unique(np.clip(candidates,0,horizon-window))
    v=values(gaps,candidates,window);i=int(v.argmin())
    return float(v[i]),float(candidates[i])

def sanity():
    assert segment_interval([-2,0],[2,0],np.array([0,0]),1,0,4)==[(1,3)]
    assert segment_interval([-2,1],[2,1],np.array([0,0]),1,0,4)==[]
    assert segment_interval([1,0],[1,0],np.array([0,0]),1,0,4)==[(0,4)]
    tested=0
    for bits in itertools.product([0,1],repeat=8):
        intervals=[(i,i+1) for i,v in enumerate(bits) if v]
        gaps=quiet_gaps(intervals,8)
        exact,_=worst_quiet(gaps,8,4)
        dense=float(values(gaps,np.arange(0,4.0001,.125),4).min())
        assert abs(exact-dense)<1e-9
        tested+=1
    # Non-integer endpoints: dense-grid minimum must lie within half step
    # because the maximum-overlap function is 1-Lipschitz in window start.
    rng=np.random.default_rng(7001)
    for _ in range(100):
        x=np.sort(rng.uniform(0,8,10)).reshape(-1,2)
        gaps=quiet_gaps(x,8);exact,_=worst_quiet(gaps,8,4)
        dense=float(values(gaps,np.linspace(0,4,4001),4).min())
        assert exact<=dense+1e-9 and dense-exact<=.000501
        tested+=1
    return dict(binary_and_random_quiet_cases=tested,segment_cases=3,status='pass')

def audit(instance,result):
    cfg=instance['cfg'];dt=cfg['step_seconds'];H=cfg['horizon']*dt;W=cfg['window']*dt
    receivers=np.asarray(cfg['community_grid'])*cfg['spacing_m'];radius=instance['radius']
    intervals=[[] for _ in receivers];mid=[[] for _ in receivers]
    for s in result['schedule']:
        path=np.asarray(instance['jobs'][s['job']]['paths'][s['route']])*cfg['spacing_m']
        legs=list(zip(path[:-1],path[1:]))+[(path[-1],path[-1])]*cfg['service']
        legs+=list(zip(path[:0:-1],path[-2::-1]))
        for k,(a,b) in enumerate(legs):
            start=(s['departure']+k)*dt
            for c,receiver in enumerate(receivers):
                intervals[c]+=segment_interval(a,b,receiver,radius,start,dt)
                if np.linalg.norm((a+b)/2-receiver)<=radius:
                    mid[c].append((start,start+dt))
    out=[]
    for c in range(len(receivers)):
        gaps=quiet_gaps(intervals[c],H)
        midpoint=float(values(quiet_gaps(mid[c],H),np.arange(0,H-W+1,dt),W).min())
        saved=60*result['metrics']['quiet_window_min_minutes_per_community'][c]
        assert abs(saved-midpoint)<1e-7
        aligned=float(values(gaps,np.arange(0,H-W+1,dt),W).min())
        continuous,start=worst_quiet(gaps,H,W)
        assert continuous<=aligned+1e-7
        out.append(dict(community=c,midpoint_seconds=midpoint,geometry_aligned_seconds=aligned,
                        continuous_seconds=continuous,worst_start_seconds=start,
                        required_seconds=result['quiet_minutes']*60,
                        continuous_violation=continuous<result['quiet_minutes']*60-1e-7))
    return out

def main():
    checks=sanity();rows=[]
    results=[json.loads(x) for x in (RUN/'results.jsonl').read_text().splitlines()]
    assert len(results)==320 and len({r['record_id'] for r in results})==320
    instances={p.stem:json.loads(p.read_text()) for p in (RUN/'instances').glob('*.json')}
    for result in results:
        details=audit(instances[result['instance']],result)
        for item in details:
            rows.append(dict(record_id=result['record_id'],instance=result['instance'],
                method=result['method'],quiet_minutes=result['quiet_minutes'],**item))
    out=BASE/'continuous_time_audit';out.mkdir(exist_ok=True)
    with (out/'community_results.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    groups=[]
    for q in [0,2,4,6]:
        for method in ['joint','min_route','cyclic','batch']:
            selected=[r for r in rows if r['quiet_minutes']==q and r['method']==method]
            groups.append(dict(quiet_minutes=q,method=method,records=len(selected)//6,
                violated_records=len({r['record_id'] for r in selected if r['continuous_violation']}),
                max_shortfall_seconds=max(max(0,r['required_seconds']-r['continuous_seconds']) for r in selected),
                max_midpoint_minus_geometry_seconds=max(r['midpoint_seconds']-r['geometry_aligned_seconds'] for r in selected),
                max_aligned_minus_continuous_seconds=max(r['geometry_aligned_seconds']-r['continuous_seconds'] for r in selected)))
    summary=dict(sanity=checks,records=len(results),community_rows=len(rows),
        violations=len({r['record_id'] for r in rows if r['continuous_violation']}),
        evaluation='simulation_only, geometric footprint; not sound or welfare validation',groups=groups)
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
