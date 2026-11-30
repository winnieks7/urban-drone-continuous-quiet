"""Uniform timeout refinement and predeclared q=6min diagnostic; preserve initial records."""
from pathlib import Path
import json,time,argparse,shutil
from solve_city import prepare,solve

BASE=Path(__file__).resolve().parent

def main(kind):
    master=json.loads((BASE/'inputs/options.json').read_text())
    original=[json.loads(x) for x in (BASE/'runs/city_pilot_v1/results.jsonl').read_text().splitlines()]
    if kind=='timeouts':tasks=[(r['instance'],r['method'],r['quiet_seconds']) for r in original if r['status']==1];seconds=30
    else:tasks=[(s['id'],method,360) for s in master['instances'] for method in master['cfg']['methods']];seconds=10
    out=BASE/'runs'/f'city_{kind}_v1';out.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(BASE.parent/'refine-logs/CITY_SOUND_FOLLOWUP_AMENDMENT.md',out/'protocol.md')
    data=None;last=None;start=time.perf_counter()
    with (out/'results.jsonl').open('w') as f:
        for name,method,q in tasks:
            instance=next(i for i in master['instances'] if i['id']==name)
            if name!=last:data=prepare(master,instance);last=name
            r=solve(master,instance,data,method,q,seconds=seconds);r['solver_limit_seconds']=seconds
            f.write(json.dumps(r)+'\n');f.flush()
            print(name,q,method,r['metrics']['served'],r['capacity_upper'],r['status'],round(r['seconds'],2),flush=True)
    (out/'completion.json').write_text(json.dumps(dict(records=len(tasks),seconds=time.perf_counter()-start),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('kind',choices=['timeouts','q6']);a=p.parse_args();main(a.kind)
