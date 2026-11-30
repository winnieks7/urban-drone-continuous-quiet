"""Six held-out dates per Shanghai tile, common tasks across two depots."""
from pathlib import Path
from datetime import datetime, timezone
import copy, hashlib, importlib.util, json, math
import numpy as np
import pandas as pd

BASE=Path(__file__).resolve().parent;CITY=BASE.parent;SCENE=CITY/'china_scene'
spec=importlib.util.spec_from_file_location('frozen_routes',CITY/'unseen/build_inputs.py')
routes_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(routes_module)
REGIONS=['lower_demand','middle_demand','higher_demand']
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')


def main():
    out=BASE/'inputs';out.mkdir(exist_ok=False)
    selected=[];cases=[];diagnostics=[]
    for ri,name in enumerate(REGIONS):
        template=json.loads((SCENE/'pilot'/name/'city.json').read_text())
        old=json.loads((SCENE/'pilot'/name/'options.json').read_text())
        xy={n['id']:n['xy'] for n in template['nodes']}
        depot={side:min(xy,key=lambda n:(math.dist(xy[n],[x,1000]),n)) for side,x in [('west',200),('east',1800)]}
        assert depot['west']==template['depot'] and depot['west']!=depot['east']
        eligible=sorted(n for n in template['eligible_demand_nodes'] if all(math.dist(xy[n],xy[d])>=250 for d in depot.values()))
        assert len(eligible)>=12
        df=pd.read_csv(SCENE/'inputs'/f'{name}_orders.csv')
        counts=df.groupby('accept_halfhour').size();windows=sorted(counts[counts>=12].index)
        excluded=old['demand_provenance']['source_window'][:10]
        days=sorted({s[:10] for s in windows if s[:10]!=excluded})
        assert len(days)>=6
        ranks=np.floor(np.linspace(0,len(days)-1,6)).astype(int).tolist()
        assert len(set(ranks))==6
        instances=[];provenance=[]
        for di,rank in enumerate(ranks):
            day=days[rank];window=min(w for w in windows if w[:10]==day)
            seed=2101+100*ri+di;rng=np.random.default_rng(seed)
            destinations=rng.choice(eligible,12,replace=False)
            pool=df[df.accept_halfhour==window].sort_values(['accept_timestamp','order_id'])
            picked=pool.iloc[np.sort(rng.choice(len(pool),12,replace=False))]
            release=(pd.to_datetime(picked.accept_timestamp)-pd.Timestamp(window)).dt.total_seconds().astype(int).tolist()
            assert all(0<=v<1800 and v%30==0 for v in release)
            inst=dict(id=f's{seed}_finite_burst',seed=seed,regime='finite_burst',n=12,
                jobs=[dict(id=i,destination_node=int(d),release=release[i],due=release[i]+600) for i,d in enumerate(destinations)])
            instances.append(inst)
            pr=dict(region=name,day=day,window=window,seed=seed,rank=rank,available_days=len(days),
                source_window_records=len(pool),source_order_ids=[int(v) for v in picked.order_id],
                source_accept_timestamps=picked.accept_timestamp.tolist(),pilot_day_excluded=excluded,
                raw_address_matching_used=False,spatial_demand='synthetic residential road nodes',time_semantics='courier acceptance offsets reused as simulation releases')
            provenance.append(pr);selected.append(pr)
            for side in ['west','east']:
                cases.append(dict(index=len(cases),region=name,environment=name+'_'+side,side=side,seed=seed,day=day,regime='finite_burst'))
        save(out/(name+'_date_selection.json'),dict(all_eligible_windows=windows,excluded_pilot_day=excluded,eligible_days=days,selections=provenance))
        dests={j['destination_node'] for inst in instances for j in inst['jobs']}
        for side in ['west','east']:
            env=name+'_'+side;folder=out/env;folder.mkdir()
            c=copy.deepcopy(template);c.update(depot=depot[side],eligible_demand_nodes=eligible,instances=instances,
                demand_provenance=provenance,side=side)
            c['summary'].update(eligible_demand_nodes=len(eligible),instances=6)
            m=copy.deepcopy(old);m.update(environment=env,instances=instances,demand_provenance=provenance)
            m['cfg'].update(seeds=[i['seed'] for i in instances],solver_threads=1,solver_presolve=True,periodic=False)
            m['routes']=routes_module.routes_for(dests,routes_module.path_maps(c,m),c,m)
            save(folder/'city.json',c);save(folder/'options.json',m)
            diagnostics.append(dict(environment=env,eligible_nodes=len(eligible),depot=depot[side],destinations=len(dests),routes=sum(map(len,m['routes'].values()))))
            print(diagnostics[-1],flush=True)
    assert len(cases)==36 and len(selected)==18
    design=dict(created_utc=datetime.now(timezone.utc).isoformat(),cases=cases,groups=36,settings=216,
        conditions=[dict(q=q,receivers=r) for q in [360,180,60] for r in [32,8]],
        shared_reference=dict(singleton_q=360,singleton_receivers=32),budget_seconds=30.,workers=4,max_requests=504,
        cfg_horizon=2700,orders_per_group=12,source='Real Shanghai maps and LaDe-derived time offsets; synthetic destination assignments')
    save(BASE/'design.json',design);save(BASE/'input_diagnostics.json',dict(passed=True,environments=diagnostics,date_samples=selected,
        input_data_sha256={str(p.relative_to(BASE)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.rglob('*.json'))}))


if __name__=='__main__':main()
