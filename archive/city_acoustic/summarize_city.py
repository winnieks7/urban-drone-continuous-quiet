from pathlib import Path
import json,csv,argparse
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def main(run):
    run=Path(run);rows=[json.loads(x) for x in (run/'results.jsonl').read_text().splitlines()]
    qs=sorted({r['quiet_seconds'] for r in rows})
    keys=[(r['instance'],r['method'],r['quiet_seconds']) for r in rows];assert len(keys)==len(set(keys))==24*len(qs)
    check=json.loads((run/'independent_checks.json').read_text());assert check['records']==len(rows) and all(c['passed'] for c in check['checks'])
    groups=[]
    for n in [8,12]:
        for q in qs:
            for method in ['joint','min_noise','batch']:
                rr=[r for r in rows if r['metrics']['offered']==n and r['quiet_seconds']==q and r['method']==method]
                assert len(rr)==4
                groups.append(dict(orders_per_seed=n,quiet_seconds=q,method=method,independent_seeds=4,offered=4*n,
                    served_lower=sum(r['metrics']['served'] for r in rr),served_upper=sum(r['capacity_upper'] for r in rr),
                    optimal_records=sum(r['status']==0 for r in rr),timeout_records=sum(r['status']==1 for r in rr),
                    capacity_certified_records=sum(r['metrics']['served']==r['capacity_upper'] for r in rr),
                    latency_seconds=sum(r['metrics']['latency_seconds'] for r in rr)))
    index={(r['instance'],r['method'],r['quiet_seconds']):r for r in rows};comparisons=[]
    for n in [8,12]:
        for q in qs:
            for baseline in ['min_noise','batch']:
                wins=ties=unresolved=0
                for seed in [501,502,503,504]:
                    j=index[(f's{seed}_n{n}','joint',q)];b=index[(f's{seed}_n{n}',baseline,q)]
                    if j['status']==b['status']==0:assert j['metrics']['served']>=b['metrics']['served']
                    if j['metrics']['served']>b['capacity_upper']:wins+=1
                    elif j['status']==b['status']==0 and j['metrics']['served']==b['metrics']['served']:ties+=1
                    else:unresolved+=1
                comparisons.append(dict(n=n,q=q,baseline=baseline,certified_capacity_wins=wins,optimal_capacity_ties=ties,unresolved=unresolved))
    stress=[]
    for shift in [-3,0,3]:
        for q in [q for q in qs if q>0]:
            cs=[c for c in check['checks'] if c['quiet_seconds']==q]
            stress.append(dict(scale_db=shift,quiet_seconds=q,records=len(cs),
                failed=sum(next(s for s in c['sample_stress'] if s['scale_db']==shift)['quiet_target_failed'] for c in cs)))
    result=dict(records=len(rows),independent_demand_seeds=4,nested_demands=[8,12],optimal=sum(r['status']==0 for r in rows),
        timeouts=sum(r['status']==1 for r in rows),capacity_certified=sum(r['metrics']['served']==r['capacity_upper'] for r in rows),seconds=sum(r['seconds'] for r in rows),groups=groups,comparisons=comparisons,
        scale_stress=stress,all_feasibility_checks_passed=True,
        scope='One-city model scenario at eight protected receivers. Four seeds; N8 is nested within N12. No urban field validation or human outcome.')
    (run/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    with (run/'capacity_summary.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=groups[0]);w.writeheader();w.writerows(groups)
    offered=[]
    master=json.loads((run.parent.parent/'inputs/options.json').read_text())
    for r in rows:
        inst=next(i for i in master['instances'] if i['id']==r['instance']);accepted={s['job']:s for s in r['schedule']}
        for j in inst['jobs']:
            a=accepted.get(j['id']);offered.append(dict(instance=r['instance'],seed=r['seed'],offered_n=inst['n'],method=r['method'],quiet_seconds=r['quiet_seconds'],
                job=j['id'],destination_node=j['destination_node'],release=j['release'],due=j['due'],accepted=a is not None,
                route=None if a is None else a['route'],departure=None if a is None else a['departure'],arrival=None if a is None else a['arrival']))
    with (run/'all_offered_jobs.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=offered[0]);w.writeheader();w.writerows(offered)
    fig,axes=plt.subplots(1,2,figsize=(10.3,4.8),layout='constrained')
    labels={'joint':'Joint routes + departures','min_noise':'Fixed min-noise routes + departures','batch':'Joint routes + 2-min batch rule'}
    colors={'joint':'#237888','min_noise':'#ba674c','batch':'#817392'}
    for n,ax in zip([8,12],axes):
        for method,marker in zip(['joint','min_noise','batch'],['o','s','^']):
            rr=[r for r in groups if r['orders_per_seed']==n and r['method']==method]
            x=np.array([r['quiet_seconds'] for r in rr])/60;lo=np.array([r['served_lower'] for r in rr]);hi=np.array([r['served_upper'] for r in rr])
            ax.plot(x,lo,marker=marker,label=labels[method],color=colors[method],alpha=.9,ms=6)
            if np.any(hi>lo):ax.errorbar(x,lo,yerr=np.vstack([np.zeros_like(lo),hi-lo]),fmt='none',color=colors[method],capsize=4,alpha=.8)
        ax.set(title=f'{n} orders per scenario (total offered: {4*n})',xlabel='Required continuous quiet per 15 min (min)',ylabel='Served jobs summed over four seeds',xticks=np.asarray(qs)/60,ylim=(0,4*n+1))
        if max(qs)>450:
            ax.axvspan(7.5,8.25,color='grey',alpha=.10)
            ax.text(7.9,4*n*.90,'Boundary\nstress',ha='center',fontsize=7,color='#666666')
        ax.grid(alpha=.2)
    axes[0].legend(fontsize=7,loc='lower left')
    fig.suptitle('Salford geometry + extrapolated acoustic model: initial scheduling comparison',fontsize=12)
    fig.supxlabel('5 s conservative bins; eight receivers; synthetic demand. Vertical bars mark unresolved capacity bounds at tested targets.',fontsize=8)
    for ext in ['png','pdf']:fig.savefig(run/f'city_capacity.{ext}',dpi=200)
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);a=p.parse_args();main(a.run)
