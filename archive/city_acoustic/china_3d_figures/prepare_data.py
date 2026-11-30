"""Derive reproducible figure data from archived geometry and checked schedules."""
from pathlib import Path
import csv
import hashlib
import importlib.util
import json
import numpy as np
from pyproj import Transformer
from shapely.geometry import shape, mapping, box
from shapely.ops import transform

BASE=Path(__file__).resolve().parent
CITY=BASE.parent
OUT=BASE/'source_data'
REGIONS=['lower_demand','middle_demand','higher_demand']


def read(p):return json.loads(p.read_text())
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def csvwrite(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def polygons(g):
    if g.geom_type=='Polygon':yield g
    elif hasattr(g,'geoms'):
        for part in g.geoms:yield from polygons(part)


def main():
    inputs={};scenes=[];extent=box(0,0,2000,2000)
    project=Transformer.from_crs(4326,32651,always_xy=True).transform
    for region in REGIONS:
        paths=[CITY/'china_scene/inputs'/f'{region}_buildings.geojson']+[
            CITY/'china_multidate/inputs'/f'{region}_{side}'/'city.json' for side in ['west','east']]
        for p in paths:inputs[str(p.relative_to(CITY))]=sha(p)
        source,west,east=[read(p) for p in paths]
        ox,oy=west['origin_utm_m'];buildings=[];outside=0;clipped=0
        for f in source['features']:
            pp=f['properties'];h=float(pp['Height']);assert np.isfinite(h) and h>0
            geo=transform(project,shape(f['geometry']))
            geo=transform(lambda x,y,z=None:(np.asarray(x)-ox,np.asarray(y)-oy),geo)
            assert geo.is_valid
            cropped=geo.intersection(extent)
            if cropped.is_empty or cropped.area<1e-9:outside+=1;continue
            clipped+=int(not extent.covers(geo))
            buildings.append(dict(id=f"{pp['source_layer']}:{pp['source_fid']}",height=h,
                function=pp['Function'],geometry=mapping(cropped)))
        lookup={b['id']:b for b in buildings}
        for r in west['receivers']:
            assert r['building_id'] in lookup
            assert abs(r['height_m']-lookup[r['building_id']]['height'])<1e-6
        scene=dict(region=region,extent_m=[0,2000,0,2000],origin_utm_m=[ox,oy],
            buildings=buildings,nodes=west['nodes'],edges=west['edges'],receivers=west['receivers'],
            west_depot=west['depot'],east_depot=east['depot'],
            counts=dict(source_features=len(source['features']),retained_features=len(buildings),
                        outside_original_tile=outside,clipped_at_original_tile=clipped,
                        polygon_parts=sum(len(list(polygons(shape(b['geometry'])))) for b in buildings),
                        polygon_holes=sum(len(p.interiors) for b in buildings for p in polygons(shape(b['geometry']))),
                        receivers=32,height_min=min(b['height'] for b in buildings),height_max=max(b['height'] for b in buildings)))
        assert len(buildings)+outside==len(source['features'])
        save(OUT/f'{region}_scene.json',scene);scenes.append(scene['counts']|{'region':region})
    rp=CITY/'china_mitigation/runs/g00/result.json';op=CITY/'china_multidate/inputs/lower_demand_west/options.json'
    old_example=CITY/'china_mitigation/summary/first_group_schedule.json'
    for p in [rp,op,old_example,CITY/'china_mitigation/INVENTORY.json']:
        inputs[str(p.relative_to(CITY))]=sha(p)
    r=read(rp);m=read(op);inst=next(i for i in m['instances'] if i['seed']==r['seed'])
    spec=importlib.util.spec_from_file_location('archived_case_figure',CITY/'china_mitigation/case_plot.py')
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    data=old.ev.core.prepare(m,inst)
    arms=[];segments=[];times=[];quiet_rows=[]
    for variant,q in [('nominal',0),('fleet3',360)]:
        arm=next(a for a in r['arms'] if a['variant']==variant and a['q']==q)
        w=arm['time_witness'];fleet=2 if variant=='nominal' else 3
        mm=old.ev.transform(m,dict(id=variant,fleet=fleet,db=0))
        assert old.ev.core.valid(mm,inst,data,w['chosen'],'joint',q)
        assert sorted(w['metrics']['served_ids'])==r['allowed_job_ids']
        assigned={o['job']:lane+1 for lane,o in old.assign(w['schedule'],fleet)}
        arm_routes=[]
        for o in sorted(w['schedule'],key=lambda x:x['job']):
            j=inst['jobs'][o['job']];route=m['routes'][str(j['destination_node'])][o['route']]
            assert abs(o['arrival']-(o['departure']+route['arrival']))<1e-6
            assert abs(o['rotor_end']-(o['departure']+route['rotor_end']))<1e-6
            assert abs(o['end']-(o['departure']+route['end']))<1e-6
            points=[]
            for li,leg in enumerate(route['legs']):
                a,b=np.array(leg['a']),np.array(leg['b'])
                t0=o['departure']+leg['start'];t1=o['departure']+leg['end']
                assert t1>t0
                if points:assert np.allclose(points[-1],[a[0],a[1],t0],atol=1e-6)
                else:points.append([float(a[0]),float(a[1]),t0])
                points.append([float(b[0]),float(b[1]),t1])
                phase='Hover' if np.allclose(a,b) else ('Outbound' if leg['end']<=route['arrival'] else 'Return')
                segments.append(dict(variant=variant,job=o['job'],route=o['route'],leg=li,phase=phase,
                    t0_s=t0,t1_s=t1,x0_m=a[0],y0_m=a[1],x1_m=b[0],y1_m=b[1],height_m=m['cfg']['height']))
            assert abs(points[-1][2]-o['rotor_end'])<1e-6
            arm_routes.append(dict(job=o['job'],route=o['route'],vehicle=assigned[o['job']],points=points,
                                  departure=o['departure'],service_completion=o['arrival'],rotor_end=o['rotor_end'],end=o['end']))
            times.append(dict(variant=variant,job=o['job'],vehicle=assigned[o['job']],route=o['route'],release_s=j['release'],
                              departure_s=o['departure'],service_completion_s=o['arrival'],rotor_end_s=o['rotor_end'],vehicle_available_s=o['end']))
        energy=data['energies'][:,:,w['chosen']].sum(axis=2)
        t,quiet=old.rolling_minimum(energy,m['cfg'])
        archived=next(a for a in read(old_example)['schedules'] if a['variant']==variant)
        assert abs(float(quiet.min())-archived['minimum_aligned_window_quiet'])<1e-8
        for start,value in zip(t,quiet):quiet_rows.append(dict(variant=variant,window_start_s=int(start),minimum_longest_quiet_s=int(value)))
        arms.append(dict(variant=variant,fleet=fleet,q=q,routes=arm_routes,minimum_aligned_quiet_s=float(quiet.min()),
                         window_start_s=t.tolist(),minimum_longest_quiet_s=quiet.tolist(),source=w['witness_source']))
    spatial_equal=True
    for a,b in zip(arms[0]['routes'],arms[1]['routes']):
        assert a['job']==b['job']
        spatial_equal &= a['route']==b['route'] and np.array_equal(np.array(a['points'])[:,:2],np.array(b['points'])[:,:2])
    assert spatial_equal
    case=dict(group=0,selection='First registered group, retained from previous illustrative figure; not selected by effect size.',
        day=r['day'],region=r['region'],seed=r['seed'],customer_ids=r['allowed_job_ids'],height_m=m['cfg']['height'],arms=arms,
        same_spatial_routes=bool(spatial_equal),notes='Flight and hover endpoints are exact; no invented takeoff or landing. Third coordinate in trajectory panels is time.')
    save(OUT/'case.json',case);csvwrite(OUT/'trajectory_segments.csv',segments);csvwrite(OUT/'schedule_times.csv',times);csvwrite(OUT/'rolling_quiet.csv',quiet_rows)
    save(BASE/'INPUT_HASHES.json',inputs)
    checks=dict(passed=True,scenes=scenes,group=0,customer_ids=r['allowed_job_ids'],same_spatial_routes=bool(spatial_equal),
        trajectory_segments=len(segments),schedule_rows=len(times),quiet_rows=len(quiet_rows),
        minimum_aligned_quiet_s=[a['minimum_aligned_quiet_s'] for a in arms],fixed_flight_height_m=60,
        lower_tile_max_building_height_m=scenes[0]['height_max'],new_optimization_calls=0,
        scope='Data-to-figure identity checks; building clearance and urban acoustic propagation are not newly validated.')
    save(BASE/'DATA_CHECKS.json',checks);print(json.dumps(checks,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
