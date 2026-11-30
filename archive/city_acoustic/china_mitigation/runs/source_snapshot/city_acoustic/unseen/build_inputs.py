"""Same-distribution demand holdout. Never reads solver results or filters seeds."""
from pathlib import Path
import copy,json,math,platform,sys,time
import numpy as np
import networkx as nx
BASE=Path(__file__).resolve().parent;CITY=BASE.parent
sys.path.insert(0,str(CITY))
from prepare_options import source_energy,make_route,PREF
SEEDS=list(range(801,807))
FAMILIES=['shortest','first8_weight5','first8_weight20','all32_weight5','all32_weight20']


def instances_for(seeds,candidates):
    assert len(candidates)==594
    result=[]
    for seed in seeds:
        rng=np.random.default_rng(seed);dest=rng.choice(sorted(candidates),12,replace=False);burst=rng.integers(0,10,12)*30
        permutation=rng.permutation(12);jitter=rng.integers(0,5,12)*30;flow=np.zeros(12,dtype=int)
        for stratum,job in enumerate(permutation):flow[job]=stratum*150+jitter[stratum]
        for regime in ['finite_burst','periodic_burst','periodic_flow']:
            release=flow if regime=='periodic_flow' else burst
            jobs=[dict(id=i,destination_node=int(d),release=int(release[i]),due=int(release[i])+600) for i,d in enumerate(dest)]
            result.append(dict(id=f's{seed}_{regime}',seed=seed,n=12,regime=regime,jobs=jobs))
    return result


def path_maps(city,master):
    cfg=master['cfg'];K=master['source']['K'];beta=master['source']['beta'];receivers=np.asarray(master['receivers']);xy={n['id']:n['xy'] for n in city['nodes']};graph=nx.Graph()
    for e in city['edges']:
        mid=(np.asarray(xy[e['a']])+np.asarray(xy[e['b']]))/2
        levels=source_energy(((receivers-mid)**2).sum(axis=1),K,beta,cfg)/(PREF**2*10**(cfg['quiet_db']/10))
        factors=[0,5*levels[:8].mean(),20*levels[:8].mean(),5*levels.mean(),20*levels.mean()]
        graph.add_edge(e['a'],e['b'],**{f'w{i}':e['length']*(1+factor) for i,factor in enumerate(factors)})
    return [nx.single_source_dijkstra_path(graph,city['depot'],weight=f'w{i}') for i in range(5)]


def routes_for(destinations,maps,city,master):
    cfg=master['cfg'];s=master['source'];xy={n['id']:n['xy'] for n in city['nodes']};receivers=np.asarray(master['receivers']);routes={}
    for dest in sorted(destinations):
        choices=[];shortest=None
        for mapping in maps:
            path=mapping[dest]
            if path in [r['nodes'] for r in choices]:continue
            length=sum(math.dist(xy[a],xy[b]) for a,b in zip(path,path[1:]))
            if shortest is None:shortest=length
            if length>cfg['route_factor']*shortest+1e-6:continue
            route=make_route(path,xy,receivers,s['K'],s['hover_K'],s['beta'],cfg)
            assert route['end']<cfg['horizon'];choices.append(route)
        assert 1<=len(choices)<=5;routes[str(dest)]=choices
    # Compare a JSON round trip because edge_slots contains tuples before serialization.
    return json.loads(json.dumps(routes))


def main():
    started=time.perf_counter();out=BASE/'inputs';out.mkdir(exist_ok=False)
    source=CITY/'coverage/inputs';first=json.loads((source/'road_west/city.json').read_text())
    candidates=first['eligible_demand_nodes'];assert len(candidates)==594 and len(set(candidates))==594
    known=instances_for(range(701,707),candidates)
    assert known==first['instances']
    instances=instances_for(SEEDS,candidates)
    dests={j['destination_node'] for i in instances for j in i['jobs']};old_dests={j['destination_node'] for i in known for j in i['jobs']}
    diagnostics={};envs=[]
    for name in ['road_west','road_east','road_shortcuts_west','road_shortcuts_east']:
        city=json.loads((source/name/'city.json').read_text());old=json.loads((source/name/'options.json').read_text())
        assert city['eligible_demand_nodes']==candidates and old['instances']==known
        assert old['receivers']==[r['xy'] for r in city['receivers']]
        maps=path_maps(city,old)
        rebuilt=routes_for(map(int,old['routes']),maps,city,old)
        assert rebuilt==old['routes'],f'Known route reproduction failed: {name}'
        newroutes=routes_for(dests,maps,city,old)
        master=copy.deepcopy(old);master.update(routes=newroutes,instances=instances,route_generation=dict(families=FAMILIES,route_factor=old['cfg']['route_factor'],source_rule='coverage/build_inputs.py',cfg_route_weights_is_legacy_metadata=True))
        master['cfg']['seeds']=SEEDS
        city.update(instances=instances)
        source_count=city['summary']['eligible_demand_nodes'];city['summary'].update(eligible_demand_nodes=594,instances=18)
        city['unseen_provenance']=dict(source=f'coverage/inputs/{name}/city.json',source_summary_eligible_demand_nodes=source_count)
        folder=out/name;folder.mkdir();(folder/'options.json').write_text(json.dumps(master)+'\n');(folder/'city.json').write_text(json.dumps(city)+'\n');envs.append(name)
        diagnostics[name]=dict(known_routes_reproduced=True,known_route_count=sum(map(len,rebuilt.values())),new_destinations=len(newroutes),new_routes=sum(map(len,newroutes.values())),max_route_end=max(r['end'] for rs in newroutes.values() for r in rs),source_summary_count=source_count)
        print(name,diagnostics[name],flush=True)
    name='road_west_fleet4';folder=out/name;folder.mkdir();m=json.loads((out/'road_west/options.json').read_text());m['environment']=name;m['cfg']['fleet']=4
    (folder/'options.json').write_text(json.dumps(m)+'\n');(folder/'city.json').write_text((out/'road_west/city.json').read_text());envs.append(name)
    design=dict(environments=envs,seeds=SEEDS,regimes=['finite_burst','periodic_burst','periodic_flow'],conditions=['q0','q6_r8','q6_r32'],problems=270,method_calls=540,workers=2,solver_seconds=10,arms=['C0_plain','C3_full'])
    (out/'design.json').write_text(json.dumps(design,indent=2)+'\n')
    diagnostics=dict(design=design,known_demand_rules_reproduced=True,route_diagnostics=diagnostics,new_unique_destinations=len(dests),development_unique_destinations=len(old_dests),overlap_destinations=sorted(dests&old_dests),overlap_count=len(dests&old_dests),candidate_nodes=594,instances_per_environment=18,demand_seeds=6,seconds=time.perf_counter()-started,
        runtime=dict(python=sys.version,numpy=np.__version__,networkx=nx.__version__,platform=platform.platform()),passed=True)
    (BASE/'input_diagnostics.json').write_text(json.dumps(diagnostics,indent=2)+'\n');print(json.dumps(diagnostics),flush=True)


if __name__=='__main__':main()
