"""Local deterministic evidence audit; not the generic ARIS integrity audit."""
from pathlib import Path
import json, hashlib, collections, math
BASE=Path(__file__).resolve().parent; CITY=BASE.parent

def main():
    entries=[]
    for name in ['source_hashes.json','input_hashes.json']:
        for path,digest in json.loads((BASE/name).read_text()).items():
            actual=hashlib.sha256((CITY/path).read_bytes()).hexdigest()
            entries.append(dict(path=path,passed=actual==digest));assert actual==digest,path
    (BASE/'source_consistency.json').write_text(json.dumps(dict(all_passed=True,records=len(entries),checks=entries),indent=2)+'\n')
    design=json.loads((BASE/'design.json').read_text());s=json.loads((BASE/'summary/summary.json').read_text())
    rows=[json.loads(x) for x in (BASE/'runs/raw_results.jsonl').read_text().splitlines()]
    ix={tuple(r[k] for k in ['environment','seed','regime','condition','algorithm']):r for r in rows}
    assert len(rows)==len(ix)==540 and len(design['cases'])==30
    actual_offered=0;completions=[]
    for case in design['cases']:
        folder=BASE/'runs'/case['environment']/f"s{case['seed']}"
        done=json.loads((folder/'completion.json').read_text());completions.append(done)
        offered=json.loads((folder/'all_offered_jobs.json').read_text());actual_offered+=len(offered)
        master=json.loads((BASE/'inputs'/case['environment']/'options.json').read_text())
        inputs={i['regime']:i for i in master['instances'] if i['seed']==case['seed']}
        assert done['records']==18 and done['offered']==216 and done['all_checks_passed']
        assert done['total_case_seconds']>=done['seconds']>=0 and done['cache_build_seconds']>=0
        for regime,inst in inputs.items():
            for condition in ['q0','q6_r8','q6_r32']:
                for arm in ['C0_plain','C3_full']:
                    key=(case['environment'],case['seed'],regime,condition,arm);r=ix[key]
                    oo=[x for x in offered if x['regime']==regime and x['condition']==condition and x['algorithm']==arm]
                    assert len(oo)==12 and len({x['job'] for x in oo})==12
                    oi={x['job']:x for x in oo};acc={x['job']:x for x in r['schedule']}
                    for j in inst['jobs']:
                        o=oi[j['id']]
                        assert (o['destination'],o['release'],o['due'])==(j['destination_node'],j['release'],j['due'])
                        assert o['accepted']==(j['id'] in acc)
                    assert sum(x['accepted'] for x in oo)==r['metrics']['served']==len(acc)
                    assert r['capacity_certified']==(r['metrics']['served']==r['capacity_upper'])
                    assert math.isfinite(r['pipeline_seconds']) and r['pipeline_seconds']>=0
    assert actual_offered==s['offered_rows']==6480
    for arm in ['C0_plain','C3_full']:
        rr=[r for r in rows if r['algorithm']==arm];ss=next(x for x in s['method_summary'] if x['algorithm']==arm and x['condition']=='all')
        assert len(rr)==ss['records']==270
        assert ss['capacity_certified']==sum(r['capacity_certified'] for r in rr)
        assert ss['gap_sum']==sum(r['capacity_upper']-r['metrics']['served'] for r in rr)
        assert collections.Counter(r['order_position'] for r in rr)=={0:135,1:135}
    result=dict(passed=True,records=540,problems=270,offered_rows=6480,completed_cases=30,
        frozen_source_input_checks=len(entries),summary_recomputed=True,all_offered_identities_recomputed=True,
        checks=s['checks'],checker_keysets='collector verified exact uniqueness/coverage; all passed',
        case_wall_sum=sum(c['total_case_seconds'] for c in completions),cache_setup_sum=sum(c['cache_build_seconds'] for c in completions),
        shared_prepare_sum=sum(p['seconds'] for c in completions for p in c['prepare_times']),
        note='Local deterministic audit only. Case wall sum is summed worker time, not queue elapsed or measured CPU time. Independent schedule checker does not independently prove MILP dual bounds. Formal experiment-audit unavailable.')
    (BASE/'local_evidence_check.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))

if __name__=='__main__':main()
