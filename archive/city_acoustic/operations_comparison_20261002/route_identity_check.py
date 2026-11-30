"""Verify whether unchanged-exposure target crossings also keep every route fixed."""
import json
from solver import BASE, CITY, core


def main():
    pairs=[]
    for group in range(36):
        g=json.loads((BASE/'runs'/f'g{group:02d}'/'result.json').read_text())
        m=json.loads((CITY/'china_multidate/inputs'/g['environment']/'options.json').read_text())
        inst=next(i for i in m['instances'] if i['seed']==g['seed']);data=core.prepare(m,inst)
        arms={r['label']:r for r in json.loads((BASE/'summary'/f'g{group:02d}_evidence.json').read_text())['arms']}
        for allowance in (0,60):
            b=arms[f'strict_exposure{allowance}_q0']['witness']
            for q in (60,180,360):
                w=arms[f'strict_exposure{allowance}_q{q}']['witness']
                if not b or not w or b['metrics']['minimum_quiet_lower_seconds']>=q or abs(w['exposure']-b['exposure'])>1e-8:continue
                assert w['metrics']['minimum_quiet_lower_seconds']>=q
                routes=lambda z:{data['opts'][k]['job']:data['opts'][k]['route'] for k in z['chosen']}
                pairs.append(dict(group=group,allowance=allowance,q=q,same_routes=routes(b)==routes(w)))
    report=dict(pairs=pairs,same_routes_groups=sorted({r['group'] for r in pairs if r['same_routes']}),
                exposure_only_groups=sorted({r['group'] for r in pairs if not r['same_routes']}))
    (BASE/'summary/route_identity_crosscheck.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Same-route crossing groups:',len(report['same_routes_groups']),'; different-route pairs:',sum(not r['same_routes'] for r in pairs))


if __name__=='__main__':main()
