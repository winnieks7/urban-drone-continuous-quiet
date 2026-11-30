"""Best known feasible schedules and valid bounds, with original solver records preserved."""
from pathlib import Path
import json,copy,math
from collections import defaultdict
from solve_city import prepare,valid

BASE=Path(__file__).resolve().parent

def main():
    master=json.loads((BASE/'inputs/options.json').read_text());groups=defaultdict(list);all_rows=[]
    for name in ['city_pilot_v1','city_timeouts_v1','city_q6_v1']:
        folder=BASE/'runs'/name;assert (folder/'completion.json').exists()
        for line in (folder/'results.jsonl').read_text().splitlines():
            r=json.loads(line);r['raw_source_run']=name
            key=(r['instance'],r['quiet_seconds'],r['method']);groups[key].append(r);all_rows.append(r)
    assert len(all_rows)==108 and len(groups)==96
    out=BASE/'runs/city_best_known_v1';out.mkdir(exist_ok=False)
    merged=[];witnesses=0
    for instance in master['instances']:
        data=prepare(master,instance)
        for q in [0,240,360,480]:
            for method in master['cfg']['methods']:
                target=groups[(instance['id'],q,method)]
                certified=[r for r in target if r['status']==0]
                best=min(certified or target,key=lambda r:r['objective'])
                if certified:assert all(r['objective']>=best['objective']-1e-6 for r in target)
                selected=best
                if best['status']!=0:
                    candidates=[r for r in all_rows if r['instance']==instance['id'] and r['quiet_seconds']==q and r['objective']<selected['objective']-1e-6]
                    for c in sorted(candidates,key=lambda r:r['objective']):
                        if valid(master,instance,data,c['chosen'],method,q):selected=c;break
                r=copy.deepcopy(best);r['seconds']=sum(a['seconds'] for a in target)
                r['raw_solver_runs']=[dict(run=a['raw_source_run'],status=a['status'],dual_bound=a['dual_bound'],objective=a['objective'],seconds=a['seconds']) for a in target]
                r['capacity_upper']=min(a['capacity_upper'] for a in target)
                duals=[a['dual_bound'] for a in target if a['dual_bound'] is not None and math.isfinite(a['dual_bound'])]
                r['dual_bound']=max(duals) if duals else None
                if selected is not best:
                    witnesses+=1
                    for field in ['chosen','schedule','metrics','objective']:r[field]=copy.deepcopy(selected[field])
                    r['solution_source']='feasible_saved_witness'
                    r['witness_source']=dict(run=selected['raw_source_run'],method=selected['method'],quiet_seconds=q)
                    r['status']=1;r['optimality_certified']=False
                r['gap']=None if r['dual_bound'] is None else max(0,(r['objective']-r['dual_bound'])/max(abs(r['objective']),1e-12))
                r['capacity_certified']=r['metrics']['served']==r['capacity_upper']
                assert r['metrics']['served']<=r['capacity_upper'] and valid(master,instance,data,r['chosen'],method,q)
                merged.append(r)
    (out/'results.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in merged))
    (out/'completion.json').write_text(json.dumps(dict(unique_problems=96,raw_solver_calls=108,records=len(merged),feasible_witness_improvements=witnesses,
        note='Saved witnesses improve feasibility bounds only; status1 remains unresolved lexicographic optimum. All raw records retained.'),indent=2)+'\n')
    print('Merged',len(merged),'problems;',witnesses,'saved-feasible-witness improvements;',sum(r['capacity_certified'] for r in merged),'capacity certificates')

if __name__=='__main__':main()
