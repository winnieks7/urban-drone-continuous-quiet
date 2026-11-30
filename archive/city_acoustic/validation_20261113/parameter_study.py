"""Finite parameter checks using frozen physical options and accepted customers."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import argparse, copy, hashlib, importlib.util, itertools, json, os, platform, sys, time
import numpy as np
BASE=Path(__file__).resolve().parent
CITY=Path(os.environ.get('QUIET_CITY_ROOT',BASE.parent))
def load_module(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
exp=load_module('admission_experiment',CITY/'admission_mitigation_20261002/experiment.py')
ev,solver=exp.ev,exp.solver
geometry=load_module('independent_geometry',CITY/'check_city.py')
read=exp.read
PARAMS=[('nominal',45.,1.05),('threshold42',42.,1.05),('threshold48',48.,1.05),('budget110',45.,1.10),('budget120',45.,1.20)]
def save(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
def easier(a,b):
 return a['theta']>=b['theta'] and a['rho']>=b['rho'] and a['q']<=b['q'] and a['fleet']>=b['fleet'] and a['db']<=b['db']
def one(task):
 out=BASE/'runs'/f"g{task['index']:02d}";out.mkdir(parents=True,exist_ok=False);start=time.perf_counter()
 original=read(CITY/'china_multidate/inputs'/task['environment']/'options.json')
 city=read(CITY/'china_multidate/inputs'/task['environment']/'city.json')
 inst=next(i for i in original['instances'] if i['seed']==task['seed'])
 old=read(CITY/'admission_mitigation_20261002/runs'/out.name/'result.json'); A=old['allowed_job_ids'];N=len(A)
 base=ev.transform(original,ev.VARIANTS[0]);d=ev.core.prepare(base,inst)
 mapping=[k for k,o in enumerate(d['opts']) if o['job'] in A]
 assert mapping==old['shared_physical_mapping']
 bank={}
 def add(ks,source):
  if ks is None:return
  ks=tuple(sorted(ks))
  if len(ks)!=N or len(set(ks))!=N or not set(ks)<=set(mapping):return
  oo=[d['opts'][k] for k in ks]
  if set(o['job'] for o in oo)!=set(A):return
  if ks in bank:return
  counts=[(r,sum(k in set(ks) for k in ids)) for r,ids in d['resources'].items()]
  bank[ks]=dict(chosen=list(ks),source=source,energy=d['energies'][:,:,list(ks)].sum(axis=2),
   fleet=max(v for r,v in counts if r[0]=='fleet'),other=all(v<=1 for r,v in counts if r[0]!='fleet'),
   latency=sum(o['latency'] for o in oo),flight=sum(o['flight'] for o in oo))
 for ks,source in ev.walk_chosen(old):add(ks,'archive:'+source)
 anchors=[base['routes'][str(inst['jobs'][j]['destination_node'])][0] for j in A]
 eanchor=sum(x['exposure_upper'] for x in anchors);fanchor=sum(x['flight_seconds'] for x in anchors)
 def feasible(e,w):
  E=w['energy']*10**(e['db']/10)
  return (w['other'] and w['fleet']<=e['fleet'] and w['flight']<=base['cfg']['route_factor']*fanchor+1e-7
   and E.sum()*base['cfg']['step']<=e['rho']*eanchor+1e-9
   and E.max()<=ev.core.PREF**2*10**(base['cfg']['peak_db']/10)*(1+1e-12)
   and solver.screening.rows_quiet(E,{**base['cfg'],'quiet_db':e['theta']},e['q']).all())
 prior=[]
 for a in old['arms']:
  if a['q'] in [180,360]:prior.append(dict(theta=45.,rho=1.05,q=a['q'],fleet=a['fleet'],db=a['db'],excluded=a['retention']['classification']=='cannot_preserve_all',source='archived:'+exp.key(a)))
 entries=[];caches={};masters={};datasets={};calls=0
 variants=ev.VARIANTS if task['index'] in [0,1] else ev.VARIANTS[:1]
 for v in variants:
  m=ev.transform(original,v);dd=ev.core.prepare(m,inst)
  assert [(o['job'],o['route'],o['departure']) for o in dd['opts']]==[(o['job'],o['route'],o['departure']) for o in d['opts']]
  datasets[v['id']]=dd
  for label,theta,rho in PARAMS:
   mm=copy.deepcopy(m);mm['cfg'].update(quiet_db=theta,exposure_factor=rho/10**(v['db']/10))
   masters[v['id'],label]=mm
   for q in ([180,360] if v['id']=='nominal' else [360]):
    e=dict(parameter=label,theta=theta,rho=rho,variant=v['id'],fleet=v['fleet'],db=v['db'],q=q)
    pool=solver.subset(dd,mapping,inst,v['fleet']);reduced,keep,diag=solver.screening.screen(mm,inst,pool,q)
    emap=[mapping[k] for k in keep];active={o['job'] for o in reduced['opts']}
    e.update(input_options=len(mapping),effective_options=len(emap),blocked_jobs=sorted(set(A)-active),excluded=bool(set(A)-active),source='singleton' if set(A)-active else None,raw=None)
    known=[x for x in prior+entries if x['excluded'] and easier(x,e)]
    if known:e.update(excluded=True,source='nested:'+str(known[0].get('source')))
    candidates=[w for w in bank.values() if feasible(e,w)]
    assert not (e['excluded'] and candidates)
    if not e['excluded'] and not candidates:
     raw=solver.solve(mm,inst,reduced,A,'joint',q,'time',10.,full=True);calls+=not raw['analytic']
     if raw['chosen'] is not None:raw['chosen']=[emap[k] for k in raw['chosen']];add(raw['chosen'],f'new:{label}:{v["id"]}:{q}')
     if raw['status']==2:e.update(excluded=True,source='full_equality_infeasible')
     e['raw']=raw
    entries.append(e);save(out/'raw_progress.json',dict(entries=entries,witnesses=[{k:w[k] for k in ['chosen','source','latency']} for w in bank.values()]));save(out/'progress.json',dict(settings=len(entries),milp_calls=calls))
 # Pool only sound implications after all allotted requests.
 for e in entries:
  candidates=[w for w in bank.values() if feasible(e,w)]
  exclusions=[x for x in prior+entries if x['excluded'] and easier(x,e)]
  assert not (candidates and exclusions),(task,e)
  e['classification']='full' if candidates else 'excluded' if exclusions else 'unresolved'
  e['witness']=None;e['geometry_check']=None
  if candidates:
   w=min(candidates,key=lambda w:(w['latency'],w['chosen']));e['witness']={k:w[k] for k in ['chosen','source','latency']}
   m=masters[e['variant'],e['parameter']];dd=datasets[e['variant']]
   ck=e['variant']
   if ck not in caches:
    dests={str(inst['jobs'][j]['destination_node']) for j in A}
    caches[ck]={(dest,i):ev.reconstruct(m,city,route) for dest,rr in m['routes'].items() if dest in dests for i,route in enumerate(rr)}
   met=ev.core.metrics(m,inst,dd,w['chosen'])
   record=dict(instance=inst['id'],status=1,method='joint',quiet_seconds=e['q'],schedule=[dd['opts'][k] for k in w['chosen']],metrics=met)
   check=geometry.check(m,city,record,caches[ck]);assert check['passed'];e['geometry_check']=check
 for a in old['arms']:
  if a['q'] not in [180,360] or (a['variant']!='nominal' and (task['index'] not in [0,1] or a['q']!=360)):continue
  e=next(x for x in entries if x['parameter']=='nominal' and x['variant']==a['variant'] and x['q']==a['q'])
  if a['retention']['classification']=='full_retention':assert e['classification']=='full'
  if a['retention']['classification']=='cannot_preserve_all':assert e['classification']=='excluded'
 result=dict(task=task,A=A,target=N,arms=entries,milp_calls=calls,seconds=time.perf_counter()-start)
 save(out/'result.json',result);print(out.name,calls,{q:[x['classification'] for x in entries if x['q']==q and x['variant']=='nominal'] for q in [180,360]},flush=True)
 return dict(index=task['index'],milp_calls=calls,settings=len(entries),seconds=result['seconds'])
def sanity():
 sys.path.insert(0,str(CITY/'operations_comparison_20261002'))
 fixture=load_module('ops_fixture',CITY/'operations_comparison_20261002/sanity.py')
 cases=[]
 for theta,rho,q,fleet in itertools.product([42.,45.,48.],[1.05,1.10,1.20],[0,60,120],[1,2]):
  m,i,d=fixture.fixture();m['cfg'].update(quiet_db=theta,exposure_factor=rho,fleet=fleet)
  d=solver.subset(d,range(len(d['opts'])),i,fleet)
  feasible=[]
  for ks in itertools.combinations(range(len(d['opts'])),2):
   if {d['opts'][k]['job'] for k in ks}!={0,1}:continue
   if solver.policy_valid(m,i,d,ks,[0,1],'joint',q):feasible.append(ks)
  reduced,keep,_=solver.screening.screen(m,i,d,q)
  raw=solver.solve(m,i,reduced,[0,1],'joint',q,'time',5.,full=True)
  if feasible:
   assert raw['status']==0
   optimum=min(sum(d['opts'][k]['latency'] for k in ks) for ks in feasible)
   assert abs(raw['upper']-optimum)<1e-7
  else:assert raw['status']==2
  cases.append(dict(theta=theta,rho=rho,q=q,fleet=fleet,passed=True))
 save(BASE/'sanity.json',dict(passed=True,cases=cases));print('Enumerated',len(cases),'fixtures')
def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['sanity','run']);a=p.parse_args()
 if a.mode=='sanity':sanity();return
 assert read(BASE/'sanity.json')['passed']
 tasks=read(CITY/'china_multidate/design.json')['cases']
 reg=BASE/'registration.json'
 if not reg.exists():
  save(reg,dict(design=PARAMS,quiet=[180,360],groups=36,case_resource_groups=[0,1],seconds=10,workers=4,python=sys.version,numpy=np.__version__,platform=platform.platform(),code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
 assert read(reg)['code_sha256']==hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
 pending=[t for t in tasks if not (BASE/'runs'/f'g{t["index"]:02d}'/'result.json').exists()]
 with ProcessPoolExecutor(max_workers=4) as pool:
  futures=[pool.submit(one,t) for t in pending]
  for f in as_completed(futures):print('Done',f.result(),flush=True)
if __name__=='__main__':main()
