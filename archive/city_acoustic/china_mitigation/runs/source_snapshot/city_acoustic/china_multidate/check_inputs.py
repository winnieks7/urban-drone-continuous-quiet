"""Verify fixed dates, source timing, paired jobs and graph paths before solves."""
from pathlib import Path
import hashlib,json,math
import numpy as np
import pandas as pd
BASE=Path(__file__).resolve().parent;SCENE=BASE.parent/'china_scene';ROOT=BASE.parents[1]


def main():
    inv=json.loads((SCENE/'INVENTORY.json').read_text())['artifacts']
    for r in inv:
        h=hashlib.sha256()
        with (ROOT/r['path']).open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
        assert h.hexdigest()==r['sha256'],r['path']
    diag=json.loads((BASE/'input_diagnostics.json').read_text())
    for p,h in diag['input_data_sha256'].items():assert hashlib.sha256((BASE/p).read_bytes()).hexdigest()==h
    sources=0;route_count=0
    for name in ['lower_demand','middle_demand','higher_demand']:
        selection=json.loads((BASE/'inputs'/f'{name}_date_selection.json').read_text())
        days=selection['eligible_days'];ranks=np.floor(np.linspace(0,len(days)-1,6)).astype(int).tolist()
        assert [s['rank'] for s in selection['selections']]==ranks
        assert len({s['day'] for s in selection['selections']})==6
        assert all(s['day']!=selection['excluded_pilot_day'] for s in selection['selections'])
        original=pd.read_csv(SCENE/'inputs'/f'{name}_orders.csv').set_index('order_id')
        west=json.loads((BASE/'inputs'/(name+'_west')/'options.json').read_text())
        east=json.loads((BASE/'inputs'/(name+'_east')/'options.json').read_text())
        assert west['instances']==east['instances'] and west['receivers']==east['receivers'] and west['source']==east['source'] and west['cfg']==east['cfg']
        for pr,inst in zip(selection['selections'],west['instances']):
            assert pr['seed']==inst['seed'] and len(set(pr['source_order_ids']))==12
            rows=original.loc[pr['source_order_ids']]
            release=(pd.to_datetime(rows.accept_timestamp)-pd.Timestamp(pr['window'])).dt.total_seconds().astype(int).tolist()
            assert [j['release'] for j in inst['jobs']]==release
            assert len({j['destination_node'] for j in inst['jobs']})==12
            assert all(j['due']-j['release']==600 for j in inst['jobs']);sources+=12
        for side,m in [('west',west),('east',east)]:
            c=json.loads((BASE/'inputs'/(name+'_'+side)/'city.json').read_text())
            assert c['instances']==m['instances'] and m['receivers']==[r['xy'] for r in c['receivers']]
            xy={n['id']:n['xy'] for n in c['nodes']};edges={tuple(sorted((e['a'],e['b']))) for e in c['edges']}
            for d,rr in m['routes'].items():
                for r in rr:
                    assert r['nodes'][0]==c['depot'] and r['nodes'][-1]==int(d)
                    assert all(tuple(sorted((a,b))) in edges for a,b in zip(r['nodes'],r['nodes'][1:]))
                    length=sum(math.dist(xy[a],xy[b]) for a,b in zip(r['nodes'],r['nodes'][1:]))
                    assert abs(length-r['length'])<1e-7 and abs(r['arrival']-(length/m['cfg']['speed']+m['cfg']['hover']))<1e-7
                    route_count+=1
    result=dict(passed=True,prior_scene_artifacts_unchanged=len(inv),source_time_records_checked=sources,graph_routes_checked=route_count,
        distinct_region_date_samples=18,paired_depot_groups=36,all_dates_disjoint_from_region_pilot=True,all_depots_share_tasks_within_date=True)
    (BASE/'input_checks.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':main()
