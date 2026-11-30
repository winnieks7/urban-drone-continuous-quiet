"""Exact monotone option screening plus a feasible capacity cutoff; not a MIP start."""
from pathlib import Path
import sys,time,math,copy
import numpy as np
BASE=Path(__file__).resolve().parent;sys.path.insert(0,str(BASE.parent))
from solve_city import solve,valid,metrics,PREF

def rows_quiet(energy,cfg,q):
    """Independent prefix-sum test of the existing padded aligned-window requirement."""
    if not q:return np.ones(energy.shape[:-1],dtype=bool)
    H=energy.shape[-1];Q=math.ceil(q/cfg['step'])+1;W=cfg['window']//cfg['step'];K=W-Q+1
    assert 1<=Q<=W<=H
    bad=energy>PREF**2*10**(cfg['quiet_db']/10)+1e-14
    if cfg.get('periodic',False):bad=np.concatenate([bad,bad],axis=-1)
    def prefix(a):return np.concatenate([np.zeros(a.shape[:-1]+(1,),dtype=np.int32),np.cumsum(a,axis=-1,dtype=np.int32)],axis=-1)
    s=prefix(bad);clear=(s[...,Q:]-s[...,:-Q])==0
    s=prefix(clear);found=s[...,K:]-s[...,:-K]
    if cfg.get('periodic',False):found=found[...,:H]
    return np.all(found>0,axis=-1)

def screen(master,instance,data,q):
    cfg=master['cfg'];E=data['energies'];n=len(data['opts']);assert E.min()>=0
    peak=PREF**2*10**(cfg['peak_db']/10)
    fail_peak=E.max(axis=(0,1))>peak*(1+1e-7)
    fail_receiver=np.full(n,-1,dtype=int)
    if q:
        for c in cfg['quiet_receiver_ids']:
            failed=~rows_quiet(E[c].T,cfg,q)
            fail_receiver[(fail_receiver<0)&failed]=c
    keep=np.flatnonzero(~fail_peak&(fail_receiver<0));mapping=np.full(n,-1,dtype=int);mapping[keep]=np.arange(len(keep))
    options=[data['opts'][k] for k in keep];energies=E[:,:,keep]
    resources={}
    for key,ks in data['resources'].items():
        mapped=[int(mapping[k]) for k in ks if mapping[k]>=0]
        if mapped:resources[key]=mapped
    C,H,_=E.shape;perjob=[]
    for j in range(instance['n']):
        ks=[k for k,o in enumerate(options) if o['job']==j]
        perjob.append(energies[:,:,ks].max(axis=2) if ks else np.zeros((C,H)))
    upper=np.sort(np.stack(perjob,axis=2),axis=2)[:,:,-cfg['fleet']:].sum(axis=2)
    reduced=dict(opts=options,resources=resources,energies=energies,upper=upper)
    diagnostic=dict(original_options=n,retained_options=len(keep),removed_options=n-len(keep),peak_failures=int(fail_peak.sum()),quiet_failures=int((fail_receiver>=0).sum()),keep_original_indices=keep.tolist(),first_failing_receiver=fail_receiver.tolist(),peak_failure_indices=np.flatnonzero(fail_peak).tolist(),active_jobs=len({o['job'] for o in options}))
    return reduced,keep,diagnostic

def greedy(master,instance,data,q,budget=2.):
    started=time.perf_counter();cfg=master['cfg'];opts=data['opts'];N=instance['n'];E=data['energies'];peak=PREF**2*10**(cfg['peak_db']/10)
    protected=cfg['quiet_receiver_ids'];caps=[];incidence=[[] for _ in opts]
    for key,ks in data['resources'].items():
        rid=len(caps);caps.append(cfg['fleet'] if key[0]=='fleet' else 1)
        for k in ks:incidence[k].append(rid)
    caps=np.asarray(caps);incidence=[np.asarray(v,dtype=int) for v in incidence]
    assert all(len(v)==len(np.unique(v)) for v in incidence)
    groups=[[k for k,o in enumerate(opts) if o['job']==j] for j in range(N)]
    r0=[master['routes'][str(j['destination_node'])][0] for j in instance['jobs']]
    ecoef=np.asarray([o['exposure']-cfg['exposure_factor']*r0[o['job']]['exposure_upper'] for o in opts])
    fcoef=np.asarray([o['flight']-cfg['route_factor']*r0[o['job']]['flight_seconds'] for o in opts])
    orders=[sorted(range(N),key=lambda j:(instance['jobs'][j]['due'],j)),sorted(range(N),key=lambda j:(r0[j]['flight_seconds'],j)),sorted(range(N),key=lambda j:(len(groups[j]),j)),np.random.default_rng(instance['seed']+1907).permutation(N).tolist()]
    best=[];details=[];attempts=0;expired=False
    for policy,order in enumerate(orders):
        if time.perf_counter()-started>=budget:break
        chosen=[];accepted=set();counts=np.zeros(len(caps),dtype=int);energy=np.zeros(E.shape[:2]);ec=fc=0.
        for round_id in range(N):
            changed=False
            for j in order:
                if j in accepted:continue
                candidates=sorted(groups[j],key=lambda k:(opts[k]['latency'],opts[k]['exposure'],k) if policy<2 else (opts[k]['exposure'],opts[k]['latency'],k))
                for k in candidates:
                    if time.perf_counter()-started>=budget:expired=True;break
                    attempts+=1
                    if ec+ecoef[k]>1e-10 or fc+fcoef[k]>1e-7:continue
                    if np.any(counts[incidence[k]]+1>caps[incidence[k]]):continue
                    trial=energy+E[:,:,k]
                    if trial.max()>peak+1e-14:continue
                    if q and not rows_quiet(trial[protected],cfg,q).all():continue
                    chosen.append(k);accepted.add(j);counts[incidence[k]]+=1;energy=trial;ec+=ecoef[k];fc+=fcoef[k];changed=True;break
                if expired:break
            if expired or not changed:break
        details.append(dict(policy=policy,served=len(chosen),rounds=round_id+1))
        if (len(chosen),-sum(opts[k]['latency'] for k in chosen))>(len(best),-sum(opts[k]['latency'] for k in best)):best=chosen[:]
        if expired:break
    return best,dict(seconds=time.perf_counter()-started,budget=budget,attempts=attempts,expired=expired,policies=details)

def analytic_record(master,instance,data,chosen,q,upper,kind):
    m=metrics(master,instance,data,chosen)
    return dict(instance=instance['id'],seed=instance['seed'],method='joint',quiet_seconds=q,status=None,solver_status=None,message=kind,seconds=0.,gap=None,dual_bound=None,capacity_upper=upper,optimality_certified=len(chosen)==upper,objective=-len(chosen),objective_kind='capacity',chosen=chosen,schedule=[data['opts'][k] for k in chosen],metrics=m,variables=0,constraints=0,nonzeros=0,solution_source=kind,solve_kind=kind)

def enhance(master,instance,original,q,budget=10.):
    started=time.perf_counter();s=time.perf_counter();reduced,keep,diag=screen(master,instance,original,q);filter_seconds=time.perf_counter()-s
    if not len(keep):
        r=analytic_record(master,instance,original,[],q,0,'analytic_no_options')
        r.update(algorithm='reduced_bound',preprocess=diag,preprocess_seconds=filter_seconds,greedy=dict(seconds=0.,served=0),solver_limit_seconds=0.,raw_milp=None,heuristic_chosen=[],heuristic_metrics=r['metrics'],capacity_certified=True,raw_solver_capacity_upper=None)
        r['pipeline_seconds']=time.perf_counter()-started;return r
    g,gd=greedy(master,instance,reduced,q,budget=min(2.,max(0.,budget-(time.perf_counter()-started))))
    original_g=[int(keep[k]) for k in g]
    # Certification against the legacy full-space checker is part of charged preprocessing.
    assert valid(master,instance,original,original_g,'joint',q)
    gd['served']=len(g);remaining=budget-(time.perf_counter()-started)
    raw=None
    if remaining>0:
        raw=solve(master,instance,reduced,'joint',q,seconds=remaining,minimum_served=len(g))
        raw['chosen']=[int(keep[k]) for k in raw['chosen']];raw['schedule']=[original['opts'][k] for k in raw['chosen']]
        raw['solver_status']=raw['status'];raw['solve_kind']='milp';raw['metrics']=metrics(master,instance,original,raw['chosen'])
        r=copy.deepcopy(raw)
    else:r=analytic_record(master,instance,original,original_g,q,diag['active_jobs'],'preprocessing_budget_exhausted')
    raw_upper=None if raw is None else raw['capacity_upper'];r['capacity_upper']=min(r['capacity_upper'],diag['active_jobs'])
    if r['metrics']['served']<len(g):
        r['chosen']=original_g;r['schedule']=[original['opts'][k] for k in original_g];r['metrics']=metrics(master,instance,original,original_g);r['objective']=-len(g);r['solution_source']='verified_greedy_bound'
    assert valid(master,instance,original,r['chosen'],'joint',q)
    assert r['metrics']['served']<=r['capacity_upper']
    r.update(algorithm='reduced_bound',preprocess=diag,preprocess_seconds=filter_seconds,greedy=gd,solver_limit_seconds=max(0.,remaining),raw_milp=raw,raw_solver_capacity_upper=raw_upper,heuristic_chosen=original_g,heuristic_metrics=metrics(master,instance,original,original_g),capacity_certified=r['metrics']['served']==r['capacity_upper'])
    # Solver diagnostics remain only about its own MILP incumbent, never the greedy fallback.
    r['raw_solver_gap']=None if raw is None else raw['gap'];r['raw_solver_dual_bound']=None if raw is None else raw['dual_bound']
    r['gap']=None;r['dual_bound']=None;r['optimality_certified']=r['capacity_certified']
    r['pipeline_seconds']=time.perf_counter()-started
    return r

def plain(master,instance,data,q,budget=10.):
    started=time.perf_counter();r=solve(master,instance,data,'joint',q,seconds=budget)
    r.update(algorithm='plain',solver_status=r['status'],solve_kind='milp',solver_limit_seconds=budget,capacity_certified=r['metrics']['served']==r['capacity_upper'],pipeline_seconds=time.perf_counter()-started)
    return r
