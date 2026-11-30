"""Visualize preregistered first zero-cost example; saved schedules only, no solve."""
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from interaction_core import *

def main():
    case=json.loads((BASE/'summary/illustrative_cases.json').read_text())['zero'];p=case['pair']
    m=json.loads((CITY/'unseen/inputs'/p['environment']/'options.json').read_text())
    m,q=configure(m,p['regime'],p['condition']);i=next(i for i in m['instances'] if i['seed']==p['seed'] and i['regime']==p['regime']);d=core.prepare(m,i)
    cfg=m['cfg'];dt=cfg['step'];H=cfg['horizon'];W=cfg['window'];threshold=core.PREF**2*10**(cfg['quiet_db']/10)
    r=case['relaxed'];f=case['full'];c=min(cfg['quiet_receiver_ids'],key=lambda c:r['metrics']['quiet_continuous_lower_seconds'][c])
    energy={k:np.tile(d['energies'][c,:,case[k]['chosen']].sum(axis=0),2) for k in ['relaxed','full']}
    # NumPy scalar+advanced indexing above yields selected-option by time.
    assert all(len(v)==2*H//dt for v in energy.values())
    occupied=[(j*dt,(j+1)*dt) for j,e in enumerate(energy['relaxed']) if e>threshold+1e-14]
    worst,start=core.worst_quiet(core.quiet_gaps(occupied,2*H),2*H,W);start%=H
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    fig,axes=plt.subplots(2,1,figsize=(10,5),sharex=True,sharey=True)
    metrics={}
    for ax,label,color in zip(axes,['relaxed','full'],['#C65D24','#297A87']):
        row=energy[label];times=np.arange(len(row))*dt;levels=10*np.log10(np.maximum(row/core.PREF**2,1e-2))
        ax.step(times/60,levels,where='post',color=color,lw=1.4)
        ax.axhline(cfg['quiet_db'],color='#515151',ls='--',lw=1)
        ax.fill_between(times/60,-20,65,where=row<=threshold+1e-14,step='post',alpha=.09,color='#297A87')
        gaps=core.quiet_gaps([(j*dt,(j+1)*dt) for j,e in enumerate(row) if e>threshold+1e-14],2*H)
        window_quiet=float(core.worst_quiet(gaps,2*H,W)[0]);window_here=float(max([max(0,min(b,start+W)-max(a,start)) for a,b in gaps],default=0))
        metrics[label]=dict(receiver=c,protected_minimum=case[label]['metrics']['minimum_quiet_lower_seconds'],same_receiver_worst=window_quiet,shown_window_longest_quiet=window_here,accepted_jobs=sorted(s['job'] for s in case[label]['schedule']))
        name='Singleton-only relaxed schedule' if label=='relaxed' else 'Full quiet-compliant schedule'
        ax.set_title(f"{name}: {case[label]['metrics']['served']} orders; shown-window quiet = {window_here:g} s",loc='left')
        ax.set_ylabel('Drone contribution\nupper bound (dBA)');ax.set_ylim(10,62);ax.set_xlim(start/60,(start+W)/60);ax.grid(axis='y',alpha=.15)
    axes[0].text((start+W)/60-.1,46,'45 dBA threshold',ha='right',fontsize=9)
    axes[1].set_xlabel('Time in repeated operating cycle (minutes)')
    fig.suptitle(f"Same four accepted orders, different routes and departures — receiver {c}",y=.99,fontsize=12)
    fig.tight_layout(rect=[0,0,1,.94]);fig.savefig(BASE/'summary/quiet_schedule_example.png',dpi=200);fig.savefig(BASE/'summary/quiet_schedule_example.pdf');plt.close(fig)
    (BASE/'summary/quiet_schedule_example.json').write_text(json.dumps(dict(selection='first registered-index zero case; no result-based filtering',pair=p,window_seconds=[start,start+W],metrics=metrics,scope='Conservative model, not measured city sound; same customer set only in this example'),indent=2)+'\n')
    print(json.dumps(metrics))
if __name__=='__main__':main()
