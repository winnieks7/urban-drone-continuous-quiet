"""Enumerate every physical option for the added customer in the proved source-only case."""
from experiment import BASE,M3,VARIANTS,ev,solver,read,save
def main():
    r=read(BASE/'runs/g01/result.json');m0=read(M3/'inputs'/r['environment']/'options.json')
    inst=next(i for i in m0['instances'] if i['seed']==r['seed'])
    assert set(r['allowed_job_ids'])-set(r['original_A'])=={11}
    assert set(r['original_A'])<set(r['allowed_job_ids'])
    rows=[]
    for v in [VARIANTS[0],VARIANTS[2]]:
        m=ev.transform(m0,v);d=ev.core.prepare(m,inst)
        for k in r['shared_physical_mapping']:
            if d['opts'][k]['job']!=11:continue
            met=ev.core.metrics(m,inst,d,[k]);energy=d['energies'][:,:,[k]].sum(axis=2)
            rows.append(dict(variant=v['id'],option=k,route=d['opts'][k]['route'],departure=d['opts'][k]['departure'],
                quiet=met['minimum_quiet_lower_seconds'],peak=met['peak_upper_db'],
                padded360=bool(solver.screening.rows_quiet(energy,m['cfg'],360).all())))
    for v,count,best in [('nominal',0,357.5),('quiet3db',16,395.)]:
        rr=[a for a in rows if a['variant']==v]
        assert len(rr)==16 and sum(a['padded360'] for a in rr)==count and max(a['quiet'] for a in rr)==best
    save(BASE/'summary/group01_added_customer.json',dict(group=1,added_customer=11,original_A=r['original_A'],
        new_A=r['allowed_job_ids'],rows=rows,selection='the complete source-only-full / fleet-only-excluded contrast at q360'))
    print('All 16 physical options checked at both source levels')
if __name__=='__main__':main()
