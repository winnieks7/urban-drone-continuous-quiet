"""Conservative acoustic-bin MILP. Scenario optimum, not continuous physical optimum."""
from pathlib import Path
import sys,json,time,math,itertools,argparse
from collections import defaultdict
import numpy as np
from scipy.optimize import milp,Bounds,LinearConstraint
from scipy.sparse import coo_matrix

BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'data_audit'))
from audit_continuous_quiet import quiet_gaps,worst_quiet
PREF=20e-6

def prepare(master,instance):
    cfg=master['cfg'];dt=cfg['step'];H=cfg['horizon']//dt;C=len(master['receivers']);opts=[];resources=defaultdict(list)
    periodic=cfg.get('periodic',False)
    if periodic:assert cfg['horizon']>=cfg['window'] and cfg['horizon']%dt==0 and cfg['window']%dt==0
    for j,job in enumerate(instance['jobs']):
        routes=master['routes'][str(job['destination_node'])];emin=min(r['exposure_upper'] for r in routes)
        for rid,r in enumerate(routes):
            if periodic:assert r['end']<cfg['horizon'],'A periodic flight and turnaround must be shorter than the period'
            last=job['due']-r['arrival'] if periodic else min(job['due']-r['arrival'],cfg['horizon']-r['end'])
            for dep in range(job['release'],int(math.floor(last))+1,cfg['departure_step']):
                k=len(opts);offset=dep//dt
                opts.append(dict(job=j,route=rid,departure=dep,arrival=dep+r['arrival'],end=dep+r['end'],
                    rotor_end=dep+r['rotor_end'],latency=dep+r['arrival']-job['release'],
                    exposure=r['exposure_upper'],flight=r['flight_seconds'],is_min_noise=r['exposure_upper']<=emin+1e-10))
                resources[('job',j)].append(k)
                for t in range(offset,int(math.ceil((dep+r['end'])/dt-1e-10))):resources[('fleet',t%H if periodic else t)].append(k)
                if cfg.get('enforce_edge_capacity',True):
                    for edge,t in r['edge_slots']:resources[('edge',edge,(t+offset)%H if periodic else t+offset)].append(k)
                hubs={offset,int(math.floor((dep+r['rotor_end']-1e-9)/dt))}
                for t in {x%H if periodic else x for x in hubs}:resources[('hub',t)].append(k)
    energies=np.zeros((C,H,len(opts)),dtype=float)
    for k,o in enumerate(opts):
        job=instance['jobs'][o['job']];r=master['routes'][str(job['destination_node'])][o['route']]
        e=np.asarray(r['energy']);start=o['departure']//dt
        slots=(start+np.arange(e.shape[1]))%H if periodic else start+np.arange(e.shape[1])
        assert len(set(slots))==len(slots)
        energies[:,slots,k]=e
    # Each accepted job chooses one option; top-fleet per-job
    # envelopes bound all possible simultaneous acoustic energy.
    perjob=np.stack([energies[:,:,[k for k,o in enumerate(opts) if o['job']==j]].max(axis=2)
                     if any(o['job']==j for o in opts) else np.zeros((C,H)) for j in range(instance['n'])],axis=2)
    upper=np.sort(perjob,axis=2)[:,:,-cfg['fleet']:].sum(axis=2)
    return dict(opts=opts,resources=resources,energies=energies,upper=upper)

def metrics(master,instance,data,chosen):
    cfg=master['cfg'];dt=cfg['step'];energy=data['energies'][:,:,chosen].sum(axis=2)
    threshold=PREF**2*10**(cfg['quiet_db']/10);H=cfg['horizon'];W=cfg['window'];quiet=[]
    periodic=cfg.get('periodic',False);check_horizon=2*H if periodic else H
    protected=cfg.get('quiet_receiver_ids',list(range(len(master['receivers']))))
    for row in energy:
        checked=np.tile(row,2) if periodic else row
        occupied=[(i*dt,(i+1)*dt) for i,e in enumerate(checked) if e>threshold+1e-14]
        quiet.append(worst_quiet(quiet_gaps(occupied,check_horizon),check_horizon,W)[0])
    options=[data['opts'][k] for k in chosen]
    return dict(served=len(chosen),offered=instance['n'],served_ids=sorted(o['job'] for o in options),
        latency_seconds=sum(o['latency'] for o in options),flight_seconds=sum(o['flight'] for o in options),
        exposure_upper_pa2_s=float(energy.sum()*dt),peak_upper_db=None if energy.max()==0 else float(10*np.log10(energy.max()/PREF**2)),
        quiet_continuous_lower_seconds=quiet,quiet_receiver_ids=protected,
        minimum_quiet_lower_seconds=min(quiet[c] for c in protected),minimum_quiet_all_receivers_seconds=min(quiet))

def valid(master,instance,data,chosen,method,q):
    cfg=master['cfg'];opts=data['opts'];selected=set(chosen)
    for key,indices in data['resources'].items():
        cap=cfg['fleet'] if key[0]=='fleet' else 1
        if sum(k in selected for k in indices)>cap:return False
    ebase=fbase=0.
    for k in chosen:
        o=opts[k];r0=master['routes'][str(instance['jobs'][o['job']]['destination_node'])][0]
        ebase+=r0['exposure_upper'];fbase+=r0['flight_seconds']
    m=metrics(master,instance,data,chosen)
    if m['exposure_upper_pa2_s']>cfg['exposure_factor']*ebase+1e-9:return False
    if m['flight_seconds']>cfg['route_factor']*fbase+1e-7:return False
    if m['peak_upper_db'] is not None and m['peak_upper_db']>cfg['peak_db']+1e-7:return False
    if method=='min_noise' and any(not opts[k]['is_min_noise'] for k in chosen):return False
    if method=='batch' and not any(all((opts[k]['departure']-p)%120<30 for k in chosen) for p in [0,30,60,90]):return False
    # Recompute the intentionally stronger aligned-window requirement.
    if q:
        dt=cfg['step'];W=cfg['window']//dt;Q=math.ceil(q/dt)+1
        energy=data['energies'][:,:,chosen].sum(axis=2);threshold=PREF**2*10**(cfg['quiet_db']/10)
        for c in cfg.get('quiet_receiver_ids',list(range(len(master['receivers'])))):
            row=energy[c];good=row<=threshold+1e-14
            starts=range(len(row)) if cfg.get('periodic',False) else range(len(row)-W+1)
            if cfg.get('periodic',False):good=np.tile(good,2)
            for s in starts:
                streak=best=0
                for v in good[s:s+W]:streak=streak+1 if v else 0;best=max(best,streak)
                if best<Q:return False
    return True

def solve(master,instance,data,method,q,seconds=None,minimum_served=None):
    started=time.perf_counter();cfg=master['cfg'];opts=data['opts'];n=len(opts);N=instance['n'];dt=cfg['step']
    capacity_only=cfg.get('objective','lexicographic')=='capacity'
    latency=np.asarray([o['latency'] for o in opts]);Lmax=sum(max((o['latency'] for o in opts if o['job']==j),default=0.) for j in range(N));M=Lmax+1
    costs=[-1.]*n if capacity_only else (-M+latency).tolist();bounds=[float(o['is_min_noise'] or method!='min_noise') for o in opts]
    rr=[];cc=[];vv=[];lb=[];ub=[]
    def var(upper=1.):costs.append(0.);bounds.append(upper);return len(costs)-1
    def add(cols,vals,low=-np.inf,high=np.inf):
        idx=len(lb);rr.extend([idx]*len(cols));cc.extend(cols);vv.extend(vals);lb.append(low);ub.append(high)
    for key,indices in data['resources'].items():add(indices,[1]*len(indices),high=cfg['fleet'] if key[0]=='fleet' else 1)
    if minimum_served is not None:
        assert capacity_only and 0<=minimum_served<=N
        add(list(range(n)),[1]*n,low=minimum_served)
    ebase=[master['routes'][str(instance['jobs'][o['job']]['destination_node'])][0]['exposure_upper'] for o in opts]
    fbase=[master['routes'][str(instance['jobs'][o['job']]['destination_node'])][0]['flight_seconds'] for o in opts]
    # Scale the integrated exposure constraint to avoid tiny coefficients.
    escale=max(max(ebase),1e-10)
    add(list(range(n)),[(o['exposure']-cfg['exposure_factor']*e)/escale for o,e in zip(opts,ebase)],high=0)
    add(list(range(n)),[o['flight']-cfg['route_factor']*f for o,f in zip(opts,fbase)],high=0)
    E=data['energies'];C,H,_=E.shape;Qthreshold=PREF**2*10**(cfg['quiet_db']/10);Pthreshold=PREF**2*10**(cfg['peak_db']/10)
    noisy=np.full((C,H),-1,int)
    protected=cfg.get('quiet_receiver_ids',list(range(C)))
    threshold_by_receiver=np.asarray([min(Qthreshold,Pthreshold) if q and c in protected else Pthreshold for c in range(C)])
    for c,t in np.argwhere(data['upper']>threshold_by_receiver[:,None]):
        row=E[c,t];idx=np.flatnonzero(row).tolist()
        if data['upper'][c,t]>Pthreshold:add(idx,(row[idx]/Pthreshold).tolist(),high=1)
        if q and c in protected and data['upper'][c,t]>Qthreshold:
            u=var();noisy[c,t]=u
            add(idx+[u],(row[idx]/Qthreshold).tolist()+[-(data['upper'][c,t]/Qthreshold-1)],high=1)
    if q:
        Q=math.ceil(q/dt)+1;W=cfg['window']//dt
        periodic=cfg.get('periodic',False)
        for c in protected:
            zs=[]
            for s in range(H if periodic else H-Q+1):
                slots=(s+np.arange(Q))%H if periodic else np.arange(s,s+Q)
                us=noisy[c,slots];us=us[us>=0].tolist()
                if not us:zs.append(-1);continue  # guaranteed quiet independently of choices
                z=var();zs.append(z);add(us+[z],[1]*len(us)+[len(us)],high=len(us))
            for s in range(H if periodic else H-W+1):
                possible=[zs[(s+k)%H] for k in range(W-Q+1)] if periodic else zs[s:s+W-Q+1]
                if -1 not in possible:add(possible,[1]*len(possible),low=1)
    if method=='batch':
        ys=[]
        for phase in [0,30,60,90]:
            y=var();ys.append(y);banned=[k for k,o in enumerate(opts) if (o['departure']-phase)%120>=30]
            add(banned+[y],[1]*len(banned)+[N],high=N)
        add(ys,[1]*len(ys),low=1,high=1)
    matrix=coo_matrix((vv,(rr,cc)),shape=(len(lb),len(costs))).tocsr()
    solver_options={'time_limit':seconds or cfg['seconds'],'mip_rel_gap':0.}
    if 'solver_threads' in cfg:
        assert isinstance(cfg['solver_threads'],int) and cfg['solver_threads']>0
        solver_options['threads']=cfg['solver_threads']
    if 'solver_presolve' in cfg:solver_options['presolve']=bool(cfg['solver_presolve'])
    raw=milp(costs,integrality=np.ones(len(costs)),bounds=Bounds(np.zeros(len(costs)),bounds),
             constraints=LinearConstraint(matrix,lb,ub),options=solver_options)
    if raw.status not in [0,1]:
        raise RuntimeError(f'Unexpected MILP failure status={raw.status}: {raw.message}')
    if raw.x is not None and not np.isfinite(raw.x).all():raise RuntimeError('Non-finite MILP incumbent')
    chosen=[] if raw.x is None else np.flatnonzero(raw.x[:n]>.5).tolist()
    if raw.x is not None and minimum_served is not None:assert len(chosen)>=minimum_served
    assert valid(master,instance,data,chosen,method,q),'Returned schedule violates scenario constraints'
    m=metrics(master,instance,data,chosen)
    dual=float(raw.mip_dual_bound) if getattr(raw,'mip_dual_bound',None) is not None else None
    if dual is not None and not math.isfinite(dual):dual=None
    capupper=N if dual is None else min(N,int(math.floor(-dual+1e-6) if capacity_only else math.floor((Lmax-dual+1e-6)/M)))
    assert capupper>=len(chosen)
    return dict(instance=instance['id'],seed=instance['seed'],method=method,quiet_seconds=q,status=int(raw.status),
        message=raw.message,seconds=time.perf_counter()-started,
        gap=float(raw.mip_gap) if getattr(raw,'mip_gap',None) is not None and math.isfinite(float(raw.mip_gap)) else None,dual_bound=dual,capacity_upper=capupper,
        optimality_certified=raw.status==0,
        objective=float(-len(chosen) if capacity_only else -M*len(chosen)+m['latency_seconds']),
        objective_kind='capacity' if capacity_only else 'lexicographic',chosen=chosen,schedule=[opts[k] for k in chosen],metrics=m,
        variables=len(costs),constraints=len(lb),nonzeros=matrix.nnz,solution_source='empty_fallback' if raw.x is None else 'milp_incumbent')

def main(out,limit):
    master=json.loads((BASE/'inputs/options.json').read_text());out=Path(out);out.mkdir(parents=True,exist_ok=False)
    (out/'config.json').write_text(json.dumps(master['cfg'],indent=2)+'\n')
    count=0;start=time.perf_counter()
    with (out/'results.jsonl').open('w') as f:
        for instance in master['instances']:
            data=prepare(master,instance)
            for q,method in itertools.product(master['cfg']['quiet_seconds'],master['cfg']['methods']):
                r=solve(master,instance,data,method,q);f.write(json.dumps(r)+'\n');f.flush();count+=1
                print(instance['id'],q,method,'served',r['metrics']['served'],'upper',r['capacity_upper'],'status',r['status'],'sec',round(r['seconds'],2),flush=True)
                if limit and count>=limit:break
            if limit and count>=limit:break
    (out/'completion.json').write_text(json.dumps(dict(records=count,expected=72 if not limit else limit,seconds=time.perf_counter()-start),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--limit',type=int,default=0);a=p.parse_args();main(a.out,a.limit)
