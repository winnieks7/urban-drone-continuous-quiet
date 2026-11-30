"""Freeze receiver displacement fields; rebuild only acoustic coefficients."""
from experiment import BASE,M3,read,save,make_route,geo
from pathlib import Path
import copy,hashlib,json
import numpy as np

def main():
    cases=read(M3/'design.json')['cases'];regions=['lower_demand','middle_demand','higher_demand'];report=[]
    fields={}
    for ri,region in enumerate(regions):
        m=read(M3/'inputs'/f'{region}_west/options.json');fields[region]={}
        for f in [1,2,3]:
            seed=2026100200+f;rng=np.random.default_rng(np.random.SeedSequence([seed,ri]))
            radius=10*np.sqrt(rng.random(32));theta=2*np.pi*rng.random(32)
            delta=np.column_stack([radius*np.cos(theta),radius*np.sin(theta)])
            fields[region][str(f)]=dict(seed=seed,region_index=ri,offsets=delta.tolist())
    save(BASE/'inputs/position_fields.json',fields)
    for env in sorted({t['environment'] for t in cases}):
        source=read(M3/'inputs'/env/'options.json');city=read(M3/'inputs'/env/'city.json')
        region=env.rsplit('_',1)[0];folder=BASE/'inputs'/env;folder.mkdir(exist_ok=False)
        coords={n['id']:n['xy'] for n in city['nodes']};baseline=np.asarray(source['receivers'])
        other=read(M3/'inputs'/f'{region}_west/options.json')
        assert source['receivers']==other['receivers']
        for field in range(4):
            m=copy.deepcopy(source);delta=np.zeros_like(baseline) if not field else np.asarray(fields[region][str(field)]['offsets'])
            m['receivers']=(baseline+delta).tolist();m['cfg'].update(quiet_receiver_ids=list(range(32)),fleet=2,solver_threads=1)
            routes={};count=0
            for dest,rr in source['routes'].items():
                routes[dest]=[]
                for r in rr:
                    new=make_route(r['nodes'],coords,np.asarray(m['receivers']),m['source']['K'],m['source']['hover_K'],m['source']['beta'],m['cfg'])
                    for name in ['nodes','length','arrival','rotor_end','end','flight_seconds']:
                        if isinstance(r[name],list):assert new[name]==r[name]
                        else:assert abs(new[name]-r[name])<1e-7
                    assert json.loads(json.dumps(new['edge_slots']))==r['edge_slots']
                    if field==0:assert np.allclose(new['energy'],r['energy'],rtol=1e-11,atol=1e-15)
                    new['exposure_anchor']=r['exposure_upper']
                    geo.reconstruct(m,city,new);count+=1
                    routes[dest].append(new)
            m['routes']=routes;m['position_field']=field;m['receiver_offsets']=delta.tolist()
            save(folder/f'field{field}.json',m)
            report.append(dict(environment=env,field=field,routes=count,position_radius_max=float(np.linalg.norm(delta,axis=1).max()),geometry_verified=True))
            print(env,'field',field,'routes',count,flush=True)
    save(BASE/'input_preflight.json',dict(passed=True,groups=36,geometries=len(report),routes=sum(r['routes'] for r in report),
        zero_perturbation_reproduced=True,paired_depot_fields=True,absolute_nominal_anchors=True,records=report))

if __name__=='__main__':main()
