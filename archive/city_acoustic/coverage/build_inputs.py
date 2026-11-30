"""Predeclared nested receiver/temporal design; no optimization or result selection."""
from pathlib import Path
import sys,json,copy,math
import numpy as np
import networkx as nx
BASE=Path(__file__).resolve().parent;CITY=BASE.parent
sys.path.insert(0,str(CITY))
from prepare_options import source_energy,make_route,PREF

def main():
    out=BASE/'inputs';out.mkdir(exist_ok=False)
    original=json.loads((CITY/'robustness/inputs/road_west/city.json').read_text())
    previous=json.loads((CITY/'robustness/inputs/road_west/options.json').read_text())
    selected=copy.deepcopy(original['receivers']);south,west,north,east=original['bbox']
    xs=111320*math.cos(math.radians((south+north)/2));ys=111320
    raw=json.loads((CITY.parent/'data_audit/salford_osm/snapshot.json').read_text());homes=[]
    for o in raw['elements']:
        geom=o.get('geometry',[])
        if o['type']!='way' or len(geom)<4 or o.get('tags',{}).get('building') not in {'house','semidetached_house','apartments','residential','dormitory','terrace','detached'}:continue
        coords=[[(v['lon']-west)*xs,(v['lat']-south)*ys] for v in geom]
        if coords[0]!=coords[-1]:continue
        pos=np.mean(coords[:-1],axis=0).tolist()
        if 0<=pos[0]<=original['width'] and 0<=pos[1]<=original['height']:homes.append(dict(osm_id=o['id'],xy=pos))
    while len(selected)<32:
        available=[h for h in homes if h['osm_id'] not in {s['osm_id'] for s in selected}]
        best=min(available,key=lambda h:(-min(math.dist(h['xy'],s['xy']) for s in selected),h['osm_id']))
        selected.append(dict(id=len(selected),**best))
    instances=[];candidates=original['eligible_demand_nodes'];assert len(candidates)==594
    for seed in range(701,707):
        rng=np.random.default_rng(seed);dest=rng.choice(sorted(candidates),12,replace=False);burst=rng.integers(0,10,12)*30
        permutation=rng.permutation(12);jitter=rng.integers(0,5,12)*30;flow=np.zeros(12,dtype=int)
        for stratum,job in enumerate(permutation):flow[job]=stratum*150+jitter[stratum]
        for regime in ['finite_burst','periodic_burst','periodic_flow']:
            releases=flow if regime=='periodic_flow' else burst
            jobs=[dict(id=i,destination_node=int(d),release=int(releases[i]),due=int(releases[i])+600) for i,d in enumerate(dest)]
            instances.append(dict(id=f's{seed}_{regime}',seed=seed,n=12,regime=regime,jobs=jobs))
    cfg=copy.deepcopy(previous['cfg']);cfg.update(seeds=list(range(701,707)),quiet_seconds=[0,360],methods=['joint'])
    K=previous['source']['K'];Kh=previous['source']['hover_K'];beta=previous['source']['beta']
    receivers=np.asarray([r['xy'] for r in selected]);xy={n['id']:n['xy'] for n in original['nodes']}
    destinations=sorted({j['destination_node'] for s in instances for j in s['jobs']});envs=[];diagnostics={}
    for kind in ['road','road_shortcuts']:
        source=json.loads((CITY/f'robustness/inputs/{kind}_west/city.json').read_text());graph=nx.Graph()
        for e in source['edges']:
            mid=(np.asarray(xy[e['a']])+np.asarray(xy[e['b']]))/2
            levels=source_energy(((receivers-mid)**2).sum(axis=1),K,beta,cfg)/(PREF**2*10**(cfg['quiet_db']/10))
            factors=[0,5*levels[:8].mean(),20*levels[:8].mean(),5*levels.mean(),20*levels.mean()]
            graph.add_edge(e['a'],e['b'],**{f'w{i}':e['length']*(1+factor) for i,factor in enumerate(factors)})
        for side in ['west','east']:
            name=f'{kind}_{side}';folder=out/name;folder.mkdir();city=json.loads((CITY/f'robustness/inputs/{name}/city.json').read_text())
            paths=[nx.single_source_dijkstra_path(graph,city['depot'],weight=f'w{i}') for i in range(5)];routes={}
            for dest in destinations:
                choices=[];shortest=None
                for mapping in paths:
                    path=mapping[dest]
                    if path in [r['nodes'] for r in choices]:continue
                    length=sum(math.dist(xy[a],xy[b]) for a,b in zip(path,path[1:]))
                    if shortest is None:shortest=length
                    if length>cfg['route_factor']*shortest+1e-6:continue
                    route=make_route(path,xy,receivers,K,Kh,beta,cfg);assert route['end']<cfg['horizon'];choices.append(route)
                routes[str(dest)]=choices
            city.update(receivers=selected,instances=instances);city['summary']['receivers']=32
            master=dict(cfg=copy.deepcopy(cfg),source=previous['source'],receivers=receivers.tolist(),routes=routes,instances=instances,environment=name)
            (folder/'city.json').write_text(json.dumps(city)+'\n');(folder/'options.json').write_text(json.dumps(master)+'\n');envs.append(name)
            diagnostics[name]=dict(destinations=len(routes),routes=sum(map(len,routes.values())),max_route_end=max(r['end'] for rs in routes.values() for r in rs))
            print(name,diagnostics[name],flush=True)
    name='road_west_fleet4';folder=out/name;folder.mkdir();master=json.loads((out/'road_west/options.json').read_text());master['environment']=name;master['cfg']['fleet']=4
    (folder/'options.json').write_text(json.dumps(master)+'\n');(folder/'city.json').write_text((out/'road_west/city.json').read_text());envs.append(name)
    design=dict(environments=envs,seeds=list(range(701,707)),regimes=['finite_burst','periodic_burst','periodic_flow'],conditions=['q0','q6_r8','q6_r32'],expected_raw_records=270,solver_seconds=10,workers=2)
    (out/'design.json').write_text(json.dumps(design,indent=2)+'\n')
    (BASE/'input_diagnostics.json').write_text(json.dumps(dict(design=design,homes=len(homes),receivers=selected,route_counts=diagnostics,independent_seeds=6),indent=2)+'\n')

if __name__=='__main__':main()
