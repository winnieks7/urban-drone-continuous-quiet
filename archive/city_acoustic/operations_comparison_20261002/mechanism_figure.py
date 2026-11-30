"""First qualifying same-route example; aggregate claims use all 36 groups."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from solver import BASE, CITY, core
from audit_continuous_quiet import quiet_gaps, worst_quiet


def main():
    chosen=None
    # Fixed illustrative selection order: group, allowance, q. Not largest improvement.
    for group in range(36):
        g=json.loads((BASE/'runs'/f'g{group:02d}'/'result.json').read_text())
        m=json.loads((CITY/'china_multidate/inputs'/g['environment']/'options.json').read_text())
        m['cfg']['quiet_receiver_ids']=list(range(32))
        inst=next(i for i in m['instances'] if i['seed']==g['seed']);data=core.prepare(m,inst)
        arms={r['label']:r for r in json.loads((BASE/'summary'/f'g{group:02d}_evidence.json').read_text())['arms']}
        for allowance in (0,60):
            b=arms[f'strict_exposure{allowance}_q0']['witness']
            if not b:continue
            for q in (60,180,360):
                w=arms[f'strict_exposure{allowance}_q{q}']['witness']
                if not w or b['metrics']['minimum_quiet_lower_seconds']>=q or w['metrics']['minimum_quiet_lower_seconds']<q:continue
                broute={data['opts'][k]['job']:data['opts'][k]['route'] for k in b['chosen']}
                wroute={data['opts'][k]['job']:data['opts'][k]['route'] for k in w['chosen']}
                if broute!=wroute:continue
                assert abs(b['exposure']-w['exposure'])<=1e-8
                chosen=(g,m,inst,data,b,w,q,allowance);break
            if chosen:break
        if chosen:break
    out=BASE/'figures'
    if chosen is None:
        (out/'mechanism_selection.json').write_text(json.dumps(dict(found=False,selection='First same-route, same-exposure pair crossing its quiet target'))+'\n');return
    g,m,inst,data,b,w,q,allowance=chosen
    dt=m['cfg']['step'];H=m['cfg']['horizon'];W=m['cfg']['window'];threshold=core.PREF**2*10**(m['cfg']['quiet_db']/10.)
    E0=data['energies'][:,:,b['chosen']].sum(axis=2);E1=data['energies'][:,:,w['chosen']].sum(axis=2)
    c=int(np.argmin(b['metrics']['quiet_continuous_lower_seconds']))
    gaps0=quiet_gaps([(i*dt,(i+1)*dt) for i,e in enumerate(E0[c]) if e>threshold+1e-14],H)
    _,start=worst_quiet(gaps0,H,W)
    fig,axes=plt.subplots(2,1,figsize=(8.2,5.1),sharex=True)
    plt.rcParams.update({'pdf.fonttype':42,'ps.fonttype':42,'font.family':'DejaVu Sans'})
    for ax,E,label,color,met in zip(axes,[E0,E1],['Exposure first','Exposure + continuous quiet'],['#777777','#0072B2'],[b['metrics'],w['metrics']]):
        db=10*np.log10(np.maximum(E[c],core.PREF**2*10**(20/10))/core.PREF**2)
        ax.step(np.arange(E.shape[1]+1)*dt,np.r_[db,db[-1]],where='post',color=color,lw=1.2)
        ax.axhline(45,color='#D55E00',ls='--',lw=.9)
        gaps=quiet_gaps([(i*dt,(i+1)*dt) for i,e in enumerate(E[c]) if e>threshold+1e-14],H)
        a,bb=max(((max(a,start),min(bb,start+W)) for a,bb in gaps if bb>start and a<start+W),key=lambda ab:ab[1]-ab[0])
        ax.axvspan(a,bb,color='#009E73',alpha=.16)
        ax.annotate(f'{bb-a:g} s in this window',((a+bb)/2,23),ha='center',fontsize=9,color='#006C4A')
        ax.set_ylim(20,65)
        ax.set_title(f'{label}: global minimum quiet = {met["minimum_quiet_lower_seconds"]:g} s',loc='left',fontsize=10)
        ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.1)
    axes[1].set_xlim(start,start+W);axes[1].set_xlabel('Time from scenario start (s)')
    fig.supylabel('Drone contribution bound (dBA)',x=.015,fontsize=10)
    fig.suptitle(f'Same customers, routes and total exposure · group {g["index"]:02d}',x=.11,ha='left',fontsize=12,fontweight='bold')
    fig.tight_layout(rect=(.025,0,1,.96))
    for suffix in ('pdf','svg','png'):fig.savefig(out/f'temporal_reorganization.{suffix}',bbox_inches='tight',dpi=300)
    record=dict(found=True,selection='First qualifying group, then allowance 0/60, then q60/180/360; unchanged route per customer',
        group=g['index'],environment=g['environment'],q=q,allowance=allowance,receiver=c,window_start=start,
        baseline=b,quiet=w,customers=len(b['chosen']),mean_time_change=(w['time']-b['time'])/len(b['chosen']))
    (out/'mechanism_selection.json').write_text(json.dumps(record,indent=2)+'\n')
    previous=(out/'CAPTIONS.md').read_text().split('\n**Temporal reorganization.**')[0].rstrip()
    (out/'CAPTIONS.md').write_text(previous+f'\n\n**Temporal reorganization.** Group {g["index"]:02d}, {g["environment"]}, fixed {len(b["chosen"])} customers. Both schedules use the same route for every customer and the same cumulative exposure. The lower schedule imposes {q} s continuous quiet; the upper schedule optimizes exposure with no quiet constraint. Both share a {allowance} s/customer completion-time allowance. The plot shows the baseline worst receiver ({c}) and its worst 900 s window, starting at {start:g} s. Shading marks the longest below-threshold interval in that displayed window; titles give the minimum over all receivers and rolling windows. Values below 20 dBA are clipped for display only. The illustrated group is the first qualifying case in the fixed selection order, not the largest improvement.\n')
    print(json.dumps({k:record[k] for k in ('group','q','allowance','receiver','customers','mean_time_change')}))


if __name__=='__main__':main()
