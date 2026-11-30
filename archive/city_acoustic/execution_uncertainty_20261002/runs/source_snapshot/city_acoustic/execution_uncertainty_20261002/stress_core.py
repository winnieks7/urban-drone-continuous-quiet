"""Acoustic perturbation adapter with fixed nominal exposure anchors."""
from pathlib import Path
import sys
import numpy as np
CITY=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(CITY));sys.path.insert(0,str(CITY/'presolve'))
import solve_city as original
import algorithm as screening
PREF=original.PREF
prepare=original.prepare
metrics=original.metrics

def components(master,instance,data,chosen,q):
    cfg=master['cfg'];opts=[data['opts'][k] for k in chosen]
    picked=set(chosen)
    resource_ok=len(picked)==len(chosen) and all(sum(k in picked for k in ks)<=(cfg['fleet'] if key[0]=='fleet' else 1) for key,ks in data['resources'].items())
    anchors=[master['routes'][str(instance['jobs'][o['job']]['destination_node'])][0] for o in opts]
    cap=cfg['exposure_factor']*sum(r['exposure_anchor'] for r in anchors)
    E=data['energies'][:,:,chosen].sum(axis=2)
    exposure=float(E.sum()*cfg['step'])
    peak=PREF**2*10**(cfg['peak_db']/10)
    return dict(resources=resource_ok,exposure=exposure<=cap+1e-9,
        flight=sum(o['flight'] for o in opts)<=cfg['route_factor']*sum(r['flight_seconds'] for r in anchors)+1e-7,
        peak=bool(E.max()<=peak*(1+1e-7)),quiet=bool(screening.rows_quiet(E[cfg['quiet_receiver_ids']],cfg,q).all()),
        exposure_actual=exposure,exposure_cap=cap,exposure_ratio=exposure/cap if cap else 0.)

def valid(master,instance,data,chosen,method,q):
    assert method=='joint'
    c=components(master,instance,data,chosen,q)
    return all(c[k] for k in ['resources','exposure','flight','peak','quiet'])
