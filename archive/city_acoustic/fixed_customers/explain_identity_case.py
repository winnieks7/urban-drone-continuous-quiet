"""Postprocessing: first registered equal-count / failed-commitment example, if any."""
import csv
from customer_core import *
from run_customers import save

def main():
    rows=list(map(json.loads,(BASE/'runs/raw_results.jsonl').read_text().splitlines()))
    pairs={key(r):r for r in csv.DictReader((CITY/'bound_closure/summary/paired_all_views.csv').open())}
    matches=sorted([r for r in rows if pairs[key(r)]['cumulative_classification']=='zero'
                    and r['cumulative']['classification']=='cannot_preserve_all'],key=lambda r:r['index'])
    if not matches:
        save(BASE/'summary/identity_example.json',dict(exists=False,selection='first registered qualifying index'))
        return
    r=matches[0];k=key(r);old,relaxed,extra=load_refs();baseline=relaxed[k]
    full=old[k];full_source='I1_F'
    if k in extra and extra[k]['metrics']['served']>full['metrics']['served']:
        full=extra[k];full_source='I2_F60'
    restricted=r['cumulative_witness'];A=set(r['allowed_job_ids'])
    assert full['metrics']['served']==r['target']==int(pairs[k]['cumulative_upper'])
    assert r['cumulative']['upper']<r['target']
    folder=CITY/'unseen/inputs'/r['environment']
    original=json.loads((folder/'options.json').read_text());city=json.loads((folder/'city.json').read_text())
    m,q=configure(original,r['regime'],r['condition'])
    inst=next(i for i in original['instances'] if i['seed']==r['seed'] and i['regime']==r['regime'])
    data=core.prepare(m,inst);dests={str(j['destination_node']) for j in inst['jobs']}
    cache={(d,j):reconstruct(original,city,route) for d,rr in original['routes'].items() if d in dests for j,route in enumerate(rr)}
    schedules=[];checks=[]
    for name,rec,required_q,upper in [('original_R',baseline,0,r['target']),
                                    (full_source,full,q,int(pairs[k]['cumulative_upper'])),
                                    ('fixed_A',restricted,q,r['cumulative']['upper'])]:
        rec=copy.deepcopy(rec);rec.update({z:r[z] for z in KEYS});rec['quiet_seconds']=required_q
        assert rec['schedule']==[data['opts'][i] for i in rec['chosen']]
        assert core.valid(m,inst,data,rec['chosen'],'joint',required_q)
        checks.append(dict(target=name,**independent(m,city,rec,cache)))
        ids=rec['metrics']['served_ids']
        schedules.append(dict(name=name,lower=len(ids),upper=upper,customers=ids,
            retained_original=sorted(A&set(ids)),dropped_original=sorted(A-set(ids)),
            added_other=sorted(set(ids)-A),quiet_lower_seconds=rec['metrics']['minimum_quiet_lower_seconds'],
            schedule=rec['schedule']))
    out=dict(exists=True,selection='smallest original registered index among I2 zero / I3 cannot-preserve-all',
             qualifying_count=len(matches),problem={z:r[z] for z in ['index']+KEYS},
             commitment=sorted(A),schedules=schedules,new_solver_status=r['new_result']['solver_status'],
             new_raw_dual=r['new_result']['raw_solver_dual_bound'],checks=checks,
             boundary='Selected schedules illustrate identity change; they do not identify an inevitably cancelled individual or a globally minimum number of customer substitutions.')
    save(BASE/'summary/identity_example.json',out)
    table='|方案|容量区间|客户ID|连续安静下界/秒|\n|---|---|---|---:|\n'
    for s in schedules:table+=f"|{s['name']}|[{s['lower']},{s['upper']}]|{s['customers']}|{s['quiet_lower_seconds']}|\n"
    text=f'''# 接单数量相同不保证保留原客户：首个登记案例

按原索引顺序选择I2容量zero且I3不能完整保留的第一个案例，不用于替代全批汇总。符合此条件的案例共{len(matches)}个；此例index {r['index']}，{r['environment']}/{r['seed']}/{r['regime']}/{r['condition']}。

{table}

原R承诺集合为{sorted(A)}。允许选择任意原订单时，完整F仍可服务{r['target']}单；但固定承诺集合后容量最多{r['cumulative']['upper']}，因此无法同时兑现这批全部承诺。这个结论只针对该固定场景及基线集合，不表示所有R最优解都这样。

图示是各一份存档排程。不能把某份排程未选中的具体客户称为必然被取消者，也不能把图中替换数称为全局最少替换数。由于累计相对预算不对删除封闭，不能由一个全局F排程机械删除新增客户来宣称剩余服务子集仍合格。

三份排程再次通过原空间约束及独立几何/资源/连续安静指标检查；这不是新增性能求解，不改变I1/I2/I3端点。完整约束为原保守填充模型，不是实际城市声学不可行证明。成本指标不在不同客户集合间作优劣比较。

数据：summary/identity_example.json；图：summary/identity_example.png。
'''
    (BASE/'IDENTITY_EXAMPLE.md').write_text(text)
    print(json.dumps({k:v for k,v in out.items() if k not in ['schedules','checks']},ensure_ascii=False))

if __name__=='__main__':main()
